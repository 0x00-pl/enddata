"""配方 → 机器映射:按机器/设施维度组织配方清单,并做容量警告(不求解)。

回答的问题:「每台机器/设施承担哪些配方?一组求解配方组需要多少台机器、
多少台气体散布机/热能池?哪里会过载或不足?」与配方求解器联合使用:
进程内直接以 SolveResult 构造 MachineMap(不经 JSON),或跨进程经
SolveResult JSON 中转(`recipe … --solve-out FILE` 产出、
`machine --solve FILE` 读回);供电与环境**只做算术校验并输出警告**,
约束建模(电力/环境求解、机器数量上限)是另行跟踪的待办,不改求解器。

模型与口径:
    机器维度   data/recipes/machine/*.json 按 machineId 分组(18 台,
               facility 与 machineId 同值);manual(多组原料)/spaceship
               (ingredients 恒空 = 定时产出)无 machineId,归入伪设施
               「手工」「飞船」列于机器清单之后,不进容量警告
    并发模型   普通机器一次执行 1 条配方;反应池(mix_pool_1)5 槽位、
               扩容反应池(mix_pool_2)8 槽位,槽位有空且配方满足时可并发
               多条(用户口径,源表无字段:buffers 是产出计数缓冲、
               FactoryFluidReactionTable 为空表)→ MACHINE_SLOTS
    占空比     预分配与求解接入统一为 机器-配方-占空比 三元组:
               占空比 = 速率(次/min)× 单次耗时(s) ÷ 60;需台数 =
               ceil(总占空比 ÷ 并发上限)(反应池按槽位摊薄),另附求解器
               保守口径 Σ per-recipe ceil 作对照
    不满速     沿用求解器口径(recipe_calc / z3):资源提取按整台全额——
               占用不满载时功耗仍满额、维持气体仍 6/min/台、散布机按台
               覆盖,不按占空比折减
    气体环境   gasEnv≠0 的配方需气体散布机供气(GAS_ENV_NAMES:惰气→
               稳定、水蒸气→湿润、酸气→酸性、息壤气→息壤);一台散布机
               6/min、最多覆盖 4 台同环境设备(JamboChen sustain-constants
               口径;--mpv 可调)。**散布机台数不求解,以 --alloc 手动输入
               为准**:模块只报各环境设备台数的事实,输入台数后按覆盖率
               校验,不足即警告
    维持气体   转化机运行需持续通入息壤系气体 6/min/台、上限 30
               (recipe_calc.MACHINE_UPKEEP;数据集侧 machineConsume 佐证)
    供电警告   热能池(power_station_1)燃料口径(JamboChen Thermal
               Bank):**台数同样不求解,以 --alloc 手动输入**,供给 =
               Σ 燃料 fuel.power × 台数,与需求 Σ 占用台数 × powerConsume
               (整台全额)比较,不足即警告;
               FactoryPowerStationTable.powerProvide=150 不采用(仅注记)。
               机器功耗读 rmxlinux 原始表 FactoryBuildingTable(与 JamboChen
               人工精校逐台一致)——analysis 层对 sources/ 的例外只读,仅此
               警告用途;sources/ 未克隆时降级「功耗未建模」,不硬编数值。
               燃料燃烧消耗 = 60/progressRound 件/min/台(仅 sources 可得);
               燃料/环境气体/维持气体一律计入消耗侧
    预分配     --alloc 机器=配方:占空比[+…](一条 = 一台实例,重复 =
               多台)/ 气体散布机=N / 热能池=燃料[:N];与 --solve 的占空比
               同域叠加。无 --solve 且无机器实例时按 18 台各 1 台全量
               估算(只列需求,不判不足)

用法:
    poetry run enddata analysis machine                                    # 全量映射 + 估算 → reports/machine-map.md
    poetry run enddata analysis recipe 分离芯 60/min --solve-out /tmp/solve.json
    poetry run enddata analysis machine --solve /tmp/solve.json            # 平面解接入(默认速率口径)
    poetry run enddata analysis machine --solve /tmp/solve.json --total    # 有限总量口径(无稳态占空比)
    poetry run enddata analysis machine --solve /tmp/solve.json \
        --alloc 气体散布机=1 --alloc 热能池=item_proc_battery_3             # 按预分配校验足缺
    poetry run enddata analysis machine \
        --alloc 精炼炉=furnance_iron_nugget_1:0.5+furnance_copper_nugget_1:0.5 \
        --alloc 反应池=pool_xiranite_poly_1:0.4+pool_copper_enr_1:0.3

测试:
    poetry run pytest tests/test_machine_map.py -q
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from analysis.recipe_calc import (
    GAS_ENV_NAMES,
    GAS_ENV_PROVIDERS,
    GAS_ENV_RATE,
    MACHINE_UPKEEP,
    STATIONS,
    name_of,
)
from tools.datasource import FetchError
from tools.tables import DATA_DIR, REPORTS_DIR, load_table

if TYPE_CHECKING:
    from analysis.solvers import SolveResult

RECIPE_DIR = DATA_DIR / "recipes"
ITEMS_DIR = DATA_DIR / "items"
REPORT_PATH = REPORTS_DIR / "machine-map.md"

PSEUDO_FACILITIES = {"manual": "手工", "spaceship": "飞船"}   # 无 machineId 站点的归组展示名

# 反应池内部槽位:槽位有空且配方满足时可并发执行多条配方(用户口径;源表无
# 该字段——buffers 为产出计数缓冲、FactoryFluidReactionTable 空表,仅物品
# 描述「可同时进行更多的化学反应」佐证);其余机器默认 1 配方/台
MACHINE_SLOTS = {"mix_pool_1": 5, "mix_pool_2": 8}

# 一台气体散布机最多覆盖的同环境设备数(JamboChen endfield-calc
# sustain-constants 口径:13×13 光环、建筑须完全在内,5×5/6×4 占地类最佳
# 填充 4 台);--mpv 可调
MACHINES_PER_VAPORIZER = 4

VAPORIZER_ID = "vaporizer_1"
VAPORIZER_NAME = "气体散布机"
POWER_STATION_ID = "power_station_1"
POWER_STATION_NAME = "热能池"
UPKEEP_RATE_CAP = 30            # 转化机供气上限(consumeRateUpperLimit,/min)


# ---------------------------------------------------------------- 数据加载
@lru_cache(maxsize=1)
def all_recipes() -> dict[str, tuple[dict, ...]]:
    """站点 → 配方 JSON 原样 dict(保留 formulaDesc/machineConsume 等全字段)。

    不复用 recipe_calc.load_recipes():其会摊平原料/产物并注入散布机合成
    条目,本模块需要原样字段与真实机器配方目录。
    """
    out: dict[str, tuple[dict, ...]] = {}
    for station in STATIONS:
        files = sorted((RECIPE_DIR / station).glob("*.json"))
        out[station] = tuple(json.loads(f.read_text(encoding="utf-8")) for f in files)
    return out


@lru_cache(maxsize=1)
def recipe_catalog() -> dict[str, dict]:
    """全站配方 id → 原样 dict(machine/manual/spaceship,含 station 字段)。"""
    return {r["id"]: r for station in STATIONS for r in all_recipes()[station]}


@dataclass(frozen=True)
class MachineGroup:
    """一台机器的配方分组视图。"""

    machine_id: str
    name: str
    recipes: tuple[dict, ...]           # 组内按 sortId 升序

    @property
    def slots(self) -> int:
        """并发上限:普通机器 1 配方/台,反应池按槽位数(见 MACHINE_SLOTS 注)。"""
        return MACHINE_SLOTS.get(self.machine_id, 1)

    @property
    def env_recipes(self) -> tuple[dict, ...]:
        """gasEnv ≠ 0 的配方。"""
        return tuple(r for r in self.recipes if int(r.get("gasEnv") or 0))

    @property
    def upkeep_gas(self) -> str | None:
        """维持气体 id(仅转化机,recipe_calc.MACHINE_UPKEEP)。"""
        return MACHINE_UPKEEP.get(self.machine_id)

    @property
    def product_names(self) -> list[str]:
        """涉及产物(去重,按 sortId 序)。"""
        out: list[str] = []
        for r in self.recipes:
            for g in r.get("outcomes", []):
                for it in g.get("group", []):
                    if (n := it.get("name") or it.get("id")) not in out:
                        out.append(n or "?")
        return out


@lru_cache(maxsize=1)
def machine_groups() -> dict[str, MachineGroup]:
    """machineId → MachineGroup(按配方数降序、machineId 升序)。"""
    grouped: dict[str, list[dict]] = {}
    for r in all_recipes()["machine"]:
        grouped.setdefault(r["machineId"], []).append(r)
    out: dict[str, MachineGroup] = {}
    for mid in sorted(grouped, key=lambda m: (-len(grouped[m]), m)):
        recipes = tuple(sorted(grouped[mid], key=lambda r: r.get("sortId") or 0))
        out[mid] = MachineGroup(mid, recipes[0].get("machineName") or mid, recipes)
    return out


@lru_cache(maxsize=1)
def machine_power() -> dict[str, int]:
    """machineId → 功耗(rmxlinux FactoryBuildingTable.powerConsume,needPower 过滤)。

    analysis 层对 sources/ 原始表的例外只读(仅本警告用途;数值与 JamboChen
    人工精校逐台一致)。sources/ 未克隆时 load_table 抛 FetchError → 返回
    空 dict,报告降级「功耗未建模」,不硬编数值。
    """
    try:
        table = load_table("FactoryBuildingTable")
    except (FetchError, OSError):
        return {}
    return {mid: int(rec.get("powerConsume") or 0) for mid, rec in table.items()
            if rec.get("needPower") and rec.get("powerConsume")}


@lru_cache(maxsize=1)
def _fuel_source_table() -> dict[str, dict]:
    """sources FactoryFuelItemTable:id → 原始记录(燃烧时长 progressRound 等)。"""
    try:
        return load_table("FactoryFuelItemTable")
    except (FetchError, OSError):
        return {}


@lru_cache(maxsize=1)
def _items_fuel() -> dict[str, dict]:
    """items 数据集内带 fuel 字段的物品:id → {name, power}(data/ 恒可得)。"""
    out: dict[str, dict] = {}
    if not ITEMS_DIR.is_dir():
        return out
    for f in sorted(ITEMS_DIR.glob("*/*.json")):
        try:
            it = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if isinstance(it, dict) and isinstance(it.get("fuel"), dict) and it["fuel"].get("power"):
            out[it["id"]] = {"name": it.get("name") or it["id"], "power": int(it["fuel"]["power"])}
    return out


@lru_cache(maxsize=1)
def fuel_catalog() -> dict[str, dict]:
    """燃料目录:id → {name, power, burn_sec}(功率优先 sources,缺则 items
    数据集;burn_sec = progressRound 燃烧时长秒,仅 sources 可得)。"""
    out: dict[str, dict] = {}
    for iid, rec in _fuel_source_table().items():
        if rec.get("powerProvide"):
            out[iid] = {"name": name_of(iid), "power": int(rec["powerProvide"]),
                        "burn_sec": int(rec.get("progressRound") or 0) or None}
    for iid, info in _items_fuel().items():
        if iid not in out:
            out[iid] = {"name": info["name"], "power": info["power"], "burn_sec": None}
    return out


# ---------------------------------------------------------------- 预分配解析
@dataclass
class Allocation:
    """预分配:机器实例(每条 机器=… 为一台,重复即多台)+ 散布机/热能池台数。"""

    instances: dict[str, list[dict[str, Fraction]]] = field(default_factory=dict)
    vaporizers: int = 0
    banks: dict[str, int] = field(default_factory=dict)    # 燃料 id → 热能池台数


def _parse_duty(token: str) -> Fraction:
    """占空比:小数 / 分数 / 百分数,值域 (0, 1]。"""
    t = token.strip()
    pct = t.endswith("%")
    if pct:
        t = t[:-1].strip()
    try:
        d = Fraction(t)
    except (ValueError, ZeroDivisionError):
        sys.exit(f"--alloc 占空比不是合法数值:{token!r}(支持 0.5、1/2、50%)")
    if pct:
        d /= 100
    if not 0 < d <= 1:
        sys.exit(f"--alloc 占空比须在 (0, 1]:{token!r}")
    return d


def _resolve_special(key: str) -> str | None:
    """特殊设施归一:散布机/热能池 → 'vaporizer' / 'bank'(其余为 None)。"""
    if key in (VAPORIZER_NAME, VAPORIZER_ID):
        return "vaporizer"
    if key in (POWER_STATION_NAME, POWER_STATION_ID):
        return "bank"
    return None


def _resolve_fuel(token: str) -> str:
    """燃料 id / 中文名 → id(fuel_catalog 校验,未识别列候选)。"""
    catalog = fuel_catalog()
    if token in catalog:
        return token
    by_name = {info["name"]: iid for iid, info in catalog.items()}
    if token in by_name:
        return by_name[token]
    cands = "、".join(f"{v['name']}({k})" for k, v in sorted(catalog.items()))
    sys.exit(f"--alloc 未识别燃料:{token!r}(候选:{cands})")


def parse_alloc(specs: list[str]) -> Allocation:
    """--alloc 列表 → Allocation;语法错误/未知机器或燃料/配方不属于该机器
    → sys.exit 并列出候选。"""
    alloc = Allocation()
    groups = machine_groups()
    name_to_id = {g.name: mid for mid, g in groups.items()}
    catalog = recipe_catalog()
    for spec in specs:
        key, sep, val = spec.partition("=")
        key, val = key.strip(), val.strip()
        if not sep or not key or not val:
            sys.exit(f"--alloc 须为 机器=配方:占空比[+…] / {VAPORIZER_NAME}=N / "
                     f"{POWER_STATION_NAME}=燃料[:N] 形式,收到:{spec!r}")
        special = _resolve_special(key)
        if special == "vaporizer":
            try:
                n = int(val)
            except ValueError:
                sys.exit(f"--alloc {VAPORIZER_NAME} 台数须为整数,收到:{val!r}")
            if n < 0:
                sys.exit(f"--alloc {VAPORIZER_NAME} 台数须非负,收到:{n}")
            alloc.vaporizers += n
            continue
        if special == "bank":
            fid, _, cnt = val.partition(":")
            fid = _resolve_fuel(fid.strip())
            try:
                n = int(cnt) if cnt.strip() else 1
            except ValueError:
                sys.exit(f"--alloc {POWER_STATION_NAME} 台数须为整数,收到:{cnt!r}")
            if n <= 0:
                sys.exit(f"--alloc {POWER_STATION_NAME} 台数须为正,收到:{n}")
            alloc.banks[fid] = alloc.banks.get(fid, 0) + n
            continue
        mid = name_to_id.get(key) or (key if key in groups else None)
        if mid is None:
            cands = "、".join(g.name for g in groups.values())
            sys.exit(f"--alloc 未识别机器:{key!r}(候选:{cands};"
                     f"特殊设施:{VAPORIZER_NAME} / {POWER_STATION_NAME})")
        g = groups[mid]
        duties: dict[str, Fraction] = {}
        for part in val.split("+"):
            rid, _, dtok = part.partition(":")
            rid = rid.strip()
            r = catalog.get(rid)
            if r is None or r.get("machineId") != mid:
                cands = "、".join(x["id"] for x in g.recipes[:8])
                more = f" 等 {len(g.recipes)} 条" if len(g.recipes) > 8 else ""
                sys.exit(f"--alloc 配方 {rid!r} 不属于 {g.name}(其配方:{cands}{more})")
            if not dtok.strip():
                sys.exit(f"--alloc 配方 {rid} 缺占空比(形式 配方:占空比),收到:{part!r}")
            d = _parse_duty(dtok)
            duties[rid] = duties.get(rid, Fraction(0)) + d
        alloc.instances.setdefault(mid, []).append(duties)
    return alloc


# ---------------------------------------------------------------- 占用推导与容量校验
@dataclass
class MachineRow:
    """一台机器的容量视图(报告「容量校验」表行)。"""

    group: MachineGroup
    owned: int                          # 已分配实例数(全量估算模式为 1)
    duty_total: Fraction | None         # Σ占空比(无任何负载为 None)
    needed: int | None                  # 需台数 = ceil(Σ占空比 ÷ 并发上限)
    needed_solver: int | None           # 求解器保守口径 = Σ per-recipe ceil
    occupied: int                       # 占用台数(功耗/环境/维持按此整台全额计)


@dataclass
class CapacityResult:
    """容量校验结果:报告与控制台共用。"""

    estimate: bool                      # 全量估算模式(无 --solve 且无机器实例)
    rows: list[MachineRow]              # 全部机器(渲染时过滤零占用的行)
    env_devices: dict[int, int]         # 气体环境 → 需供气的设备台数(事实;台数不求解)
    power_demand: int | None            # Σ占用×功耗(功耗未建模为 None)
    supply: int                         # Σ燃料功率×热能池台数(手动输入)
    warnings: list[str]                 # ⚠ 警告(不足/过载/超上限)
    notes: list[str]                    # 需求估算与口径说明
    consumption: list[str]              # 消耗侧清单(燃料/环境气体/维持气体)


def _fmt_pct(d: Fraction) -> str:
    """占空比 → 百分比显示(整值不带小数)。"""
    v = float(d) * 100
    return f"{v:.0f}%" if abs(v - round(v)) < 1e-9 else f"{v:.1f}%"


# ---------------------------------------------------------------- 映射视图
class MachineMap:
    """配方 → 机器映射视图:求解平面解(SolveResult)+ 预分配 → 占用推导、
    容量警告与报告渲染。

    输入接口:
        进程内   MachineMap(result, per_min=True, alloc=…, mpv=…)——
                 SolveResult 直入,不经 JSON(与求解器联合使用的首选);
        跨进程   SolveResult.to_json()/from_json()(analysis.solvers):
                 recipe 子命令 --solve-out 产出 JSON,load_solve(FILE) 读回,
                 取代旧版 recipe --json(to_dict 子集)的传输格式
    语义:per_min=True 时 result.crafts 为 次/min(速率口径,可推导稳态
    占空比);False 为有限总次数(只做涉及清单)。只做警告层算术,不求解;
    数据加载(配方目录/功耗/燃料)为模块级缓存服务,与本类解耦。
    """

    def __init__(self, result: SolveResult | None = None, per_min: bool = True,
                 alloc: Allocation | None = None, mpv: int = MACHINES_PER_VAPORIZER) -> None:
        self.result = result
        self.per_min = per_min
        self.alloc = alloc if alloc is not None else Allocation()
        self.mpv = mpv
        catalog = recipe_catalog()
        self.counts: dict[str, Fraction] = {}    # 机器配方 id → 次/min(速率)或总次数
        skipped: list[str] = []
        if result is not None:
            for rid, n in result.crafts.items():
                r = catalog.get(rid)
                if r is None:
                    sys.exit(f"求解平面解引用未知配方 {rid!r}:data/recipes 数据集可能过期,"
                             "请重跑 poetry run enddata collection recipes")
                if r.get("station") == "machine":
                    self.counts[rid] = self.counts.get(rid, Fraction(0)) + n
                else:
                    skipped.append(rid)
        self.skipped: tuple[str, ...] = tuple(skipped)   # 手工/飞船配方(无机器占用,仅提示)

    def check(self) -> CapacityResult:
        """占用推导 + 容量校验(纯算术,不求解)。

        占空比 = 速率 × 单次耗时 ÷ 60;需台数 = ceil(Σ占空比 ÷ 并发上限)
        (反应池按槽位摊薄);求解器口径 = Σ per-recipe ceil(对照)。资源提取
        (功耗/维持气体/散布机覆盖)一律按占用台数整台全额,不按占空比折减。
        """
        alloc, mpv = self.alloc, self.mpv
        groups = machine_groups()
        power = machine_power()
        catalog = recipe_catalog()
        estimate = self.result is None and not alloc.instances
        warnings: list[str] = []
        notes: list[str] = []

        # 求解占空比(速率口径);有限总量口径只记「涉及机器」,不推导稳态占用
        solve_duty: dict[str, dict[str, Fraction]] = {}
        involved: set[str] = set()
        if self.result is not None:
            for rid, n in self.counts.items():
                r = catalog[rid]
                if self.per_min:
                    sec = r.get("craftTimeSec")
                    if not sec:
                        notes.append(f"配方 {rid} 无耗时数据,未计占空比")
                        continue
                    d = n * Fraction(str(sec)) / 60
                    solve_duty.setdefault(r["machineId"], {})
                    solve_duty[r["machineId"]][rid] = \
                        solve_duty[r["machineId"]].get(rid, Fraction(0)) + d
                else:
                    involved.add(r["machineId"])

        # 手动实例逐台校验过载(Σ占空比 ≤ 并发上限)
        for mid, insts in sorted(alloc.instances.items()):
            g = groups[mid]
            for i, duties in enumerate(insts, 1):
                total = sum(duties.values(), Fraction(0))
                if total > g.slots:
                    recipes = "+".join(sorted(duties))
                    warnings.append(f"⚠ 机器过载:{g.name} 第 {i} 台 Σ占空比 {_fmt_pct(total)}"
                                    f" 超过并发上限 {g.slots}({recipes})")

        # 每机器的占用视图
        rows: list[MachineRow] = []
        duties_by_machine: dict[str, dict[str, Fraction]] = {}
        for mid, g in groups.items():
            manual = alloc.instances.get(mid, [])
            duties = dict(solve_duty.get(mid, {}))
            for inst in manual:
                for rid, d in inst.items():
                    duties[rid] = duties.get(rid, Fraction(0)) + d
            duties_by_machine[mid] = duties
            duty_total = sum(duties.values(), Fraction(0))
            owned = 1 if estimate else len(manual)
            if duty_total:
                needed = math.ceil(duty_total / g.slots)
            else:
                needed = 1 if (not estimate and mid in involved) else 0
            occupied = max(owned, needed)
            if not estimate and needed > owned:
                if owned:
                    warnings.append(f"⚠ {g.name}:已分配 {owned} 台,负载需 {needed} 台"
                                    f"(缺 {needed - owned} 台;Σ占空比 {_fmt_pct(duty_total)}"
                                    f" ÷ 并发 {g.slots})")
                else:
                    notes.append(f"机器需求:{g.name} 需 {needed} 台(未预分配;"
                                 f"Σ占空比 {_fmt_pct(duty_total)} ÷ 并发 {g.slots})")
            rows.append(MachineRow(g, owned, duty_total or None, needed or None,
                                   sum(math.ceil(d) for d in duties.values()) or None,
                                   occupied))
        row_by_mid = {r.group.machine_id: r for r in rows}

        # 气体环境设备(按占用台数计,保守)——散布机台数不求解,以 --alloc 手动输入为准
        env_devices: dict[int, list[tuple[str, int]]] = {}
        for row in rows:
            if not row.occupied:
                continue
            envs: set[int] = set()
            if estimate:
                envs = {int(r.get("gasEnv") or 0) for r in row.group.recipes}
            else:
                envs = {int(catalog[rid].get("gasEnv") or 0)
                        for rid, d in duties_by_machine[row.group.machine_id].items() if d}
                if row.group.machine_id in involved:   # 有限总量口径:涉及即按其环境配方保守计
                    envs |= {int(r.get("gasEnv") or 0) for r in row.group.recipes}
            envs -= {0}
            for e in envs:
                env_devices.setdefault(e, []).append((row.group.name, row.occupied))
        env_count = {e: sum(n for _, n in devs) for e, devs in env_devices.items()}
        env_desc = "、".join(f"{GAS_ENV_NAMES[e]} {n} 台" for e, n in sorted(env_count.items()))
        need_total = sum(math.ceil(c / mpv) for c in env_count.values())
        if env_count:
            if alloc.vaporizers:
                if alloc.vaporizers < need_total:
                    warnings.append(f"⚠ {VAPORIZER_NAME}覆盖不足:{env_desc};每台最多覆盖 {mpv} 台"
                                    f"同环境设备(--mpv),已配 {alloc.vaporizers} 台,至少需 {need_total} 台")
                else:
                    notes.append(f"{VAPORIZER_NAME}已配 {alloc.vaporizers} 台,覆盖充足({env_desc})")
            else:
                notes.append(f"环境设备:{env_desc};{VAPORIZER_NAME}台数以 --alloc 手动输入为准"
                             f"(每台最多覆盖 {mpv} 台同环境设备,供气 6/min×台)")
        elif alloc.vaporizers:
            notes.append(f"{VAPORIZER_NAME}已配 {alloc.vaporizers} 台(当前无气体环境需求)")

        # 供电(燃料口径):需求 = Σ占用×功耗(整台全额);热能池台数同样不求解,
        # 供给 = 手动输入台数 × 燃料功率,与需求比较
        power_demand = (sum(power.get(r.group.machine_id, 0) * r.occupied for r in rows)
                        if power else None)
        supply = sum(f["power"] * n for f, n in
                     ((fuel_catalog()[fid], n) for fid, n in alloc.banks.items()))
        if power_demand is not None:
            if alloc.banks:
                if supply < power_demand:
                    warnings.append(f"⚠ {POWER_STATION_NAME}供电不足:需求 {power_demand}"
                                    f"(Σ占用台数×功耗,整台全额),供给 {supply},缺 {power_demand - supply}")
                else:
                    notes.append(f"{POWER_STATION_NAME}供电 {supply} ≥ 需求 {power_demand}"
                                 f"(余量 {supply - power_demand})")
            elif power_demand:
                notes.append(f"供电需求 {power_demand}(Σ占用×功耗);{POWER_STATION_NAME}台数以 "
                             f"--alloc 手动输入为准(供给 = Σ 燃料功率 × 台数)")
        elif alloc.banks:
            notes.append("机器功耗未建模(sources/ 未克隆),热能池供电无法校验")

        # 消耗侧清单 + 转化机维持(整台全额,超上限告警)
        consumption: list[str] = []
        for mid, gas in sorted(MACHINE_UPKEEP.items()):
            trow = row_by_mid.get(mid)
            if not trow or not trow.occupied:
                continue
            upkeep_rate = int(GAS_ENV_RATE) * trow.occupied
            consumption.append(f"{trow.group.name} 维持 {name_of(gas)} {upkeep_rate}/min"
                               f"({trow.occupied} 台 × 6,整台全额)")
            if upkeep_rate > UPKEEP_RATE_CAP:
                warnings.append(f"⚠ 转化机供气超上限:{name_of(gas)} {upkeep_rate}/min > {UPKEEP_RATE_CAP}"
                                f"(consumeRateUpperLimit;{trow.occupied} 台 × 6/min,超限口径按封顶计)")
        if env_count and alloc.vaporizers and alloc.vaporizers >= need_total:
            for e in sorted(env_count):
                if pair := GAS_ENV_PROVIDERS.get(e):
                    ve = math.ceil(env_count[e] / mpv)     # 最小可行分配,仅供消耗侧列示
                    consumption.append(f"{GAS_ENV_NAMES[e]}供气 {name_of(pair[0])} "
                                       f"{int(GAS_ENV_RATE) * ve}/min({ve} 台{VAPORIZER_NAME},最小分配)")
        for fid, cnt in sorted(alloc.banks.items()):
            info = fuel_catalog()[fid]
            if info["burn_sec"]:
                burn_rate = Fraction(cnt * 60, info["burn_sec"])
                consumption.append(f"{POWER_STATION_NAME}×{cnt} 烧 {info['name']}"
                                   f" {float(burn_rate):g}/min 件(供电 {info['power'] * cnt})")
            else:
                consumption.append(f"{POWER_STATION_NAME}×{cnt} 烧 {info['name']}"
                                   f"(供电 {info['power'] * cnt};燃烧速率未建模,缺 sources)")

        if self.result is not None:
            if not self.per_min:
                notes.append(f"有限总量口径(--total):{len(self.counts)} 条"
                             "机器配方只做涉及清单,无稳态占空比——建议用速率口径(如 60/min)求解后接入")
            if self.skipped:
                names = "、".join(_recipe_label(catalog[rid]) for rid in self.skipped)
                notes.append(f"跳过 {len(self.skipped)} 条手工/飞船配方(无机器占用):{names}")

        return CapacityResult(estimate=estimate, rows=rows, env_devices=env_count,
                              power_demand=power_demand, supply=supply,
                              warnings=warnings, notes=notes, consumption=consumption)

    def report(self) -> str:
        """机器维度报告:有输入(--solve/--alloc)输出精简「方案视图」
        (占用表 + 链上配方 + 设施校验 + 警告);无输入输出全量映射
        (机器清单/配方明细/警告区)供参考。"""
        if (self.result is not None or self.alloc.instances
                or self.alloc.vaporizers or self.alloc.banks):
            return self._plan_report()
        return self._full_report()

    def _plan_report(self) -> str:
        """方案视图:只呈现本方案的占用、链上配方与足缺校验(精简,可读优先)。"""
        result = self.check()
        groups = machine_groups()
        catalog = recipe_catalog()
        lines: list[str] = []

        lines.append("# 配方 → 机器映射 · 方案视图")
        lines.append("")
        if self.result is not None:
            mode = "速率口径(次/min)" if self.per_min else "有限总量口径(次)"
            lines.append(f"- 接入求解平面解:{len(self.counts)} 条机器配方({mode}口径)"
                         + (f";跳过 {len(self.skipped)} 条手工/飞船配方(无机器占用)"
                            if self.skipped else ""))
        if self.alloc.instances:
            inst_n = sum(len(v) for v in self.alloc.instances.values())
            banks_n = sum(self.alloc.banks.values())
            lines.append(f"- 预分配:机器 {inst_n} 台实例、{VAPORIZER_NAME} "
                         f"{self.alloc.vaporizers} 台、{POWER_STATION_NAME} {banks_n} 台")
        lines.append(f"- 口径:需台数 = ceil(Σ占空比 ÷ 并发);不满速按整台全额计功耗/维持/覆盖;"
                     f"{VAPORIZER_NAME}/{POWER_STATION_NAME} 台数为手动输入,足缺只校验不求解")
        lines.append("")

        active = [r for r in result.rows if r.owned or r.occupied or r.duty_total]
        if active:
            lines.append("## 机器占用")
            lines.append("")
            lines.append("| 机器 | 并发 | Σ占空比 | 需台数(槽位口径) | 需台数(求解器口径) | 已分配 | 占用 |")
            lines.append("|---|---|---|---|---|---|---|")
            for mrow in active:
                duty = _fmt_pct(mrow.duty_total) if mrow.duty_total is not None else "—"
                lines.append(f"| {mrow.group.name} | {mrow.group.slots} | {duty} | {mrow.needed or '—'} "
                             f"| {mrow.needed_solver or '—'} | {mrow.owned} | {mrow.occupied} |")
            lines.append("")

        if self.counts:
            order = {mid: i for i, mid in enumerate(groups)}
            lines.append(f"## 链上配方明细({len(self.counts)} 条)")
            lines.append("")
            lines.append("| 配方 | 描述 | 机器 | 速率 | 占空比 | 原料 | 产物 | 环境 |")
            lines.append("|---|---|---|---|---|---|---|---|")
            for rid in sorted(self.counts, key=lambda r: (order.get(catalog[r]["machineId"], 99), r)):
                rec = catalog[rid]
                g = groups[rec["machineId"]]
                duty = (_fmt_pct(self.counts[rid] * Fraction(str(rec.get("craftTimeSec") or 0)) / 60)
                        if self.per_min and rec.get("craftTimeSec") else "—")
                unit = "/min" if self.per_min else ""
                env = GAS_ENV_NAMES.get(int(rec.get("gasEnv") or 0), "—")
                lines.append(f"| {rid} | {rec.get('formulaDesc') or '—'} | {g.name} "
                             f"| ×{self.counts[rid]}{unit} | {duty} "
                             f"| {_sides_str(rec.get('ingredients', []))} "
                             f"| {_sides_str(rec.get('outcomes', []))} | {env} |")
            lines.append("")

        if self.counts:
            lines.append("## 产线图(mermaid)")
            lines.append("")
            lines.append("```mermaid")
            lines.append(self._mermaid())
            lines.append("```")
            lines.append("")

        if result.notes:
            lines.append("## 设施与需求")
            lines.append("")
            # 「机器需求」与上方占用表重复,方案视图只保留设施/口径类说明
            lines += [f"- {n}" for n in result.notes if not n.startswith("机器需求:")]
            lines.append("")
        if result.consumption:
            lines.append("消耗侧(燃料/气体,整台全额口径):")
            lines += [f"- {c}" for c in result.consumption]
            lines.append("")
        lines.append("## ⚠ 警告")
        lines.append("")
        if result.warnings:
            lines += [*result.warnings, ""]
        else:
            lines.append("(无容量警告;供电与环境只警告,不求解)")
            lines.append("")
        lines.append("完整机器清单与全量配方明细见无参模式报告"
                     "(`poetry run enddata analysis machine`)。")
        return "\n".join(lines)

    def _mermaid(self) -> str:
        """产线图(mermaid flowchart LR):机器·配方为节点,外部需求(净缺口,
        圆角)→ 机器 → 产出/副产(净盈余,双方括号);单入单出的中间品收缩为
        直连边(端点不收缩);速率为每分钟口径(有限总量为次数),gasEnv 配方
        在节点标注环境。"""
        catalog = recipe_catalog()
        groups = machine_groups()
        unit = "/min" if self.per_min else ""

        def fmt(q: Fraction) -> str:
            return str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"

        edges: dict[tuple[str, str], Fraction] = {}
        net: dict[str, Fraction] = {}
        names: dict[str, str] = {}
        for rid, n in self.counts.items():
            rec = catalog[rid]
            for side, sign in (("ingredients", -1), ("outcomes", 1)):
                for grp in rec.get(side, []):
                    for it in grp.get("group", []):
                        iid = it.get("id") or it.get("name") or "?"
                        names[iid] = it.get("name") or iid
                        q = n * it.get("count", 0)
                        src, dst = (("I_" + iid, "R_" + rid) if sign < 0
                                    else ("R_" + rid, "I_" + iid))
                        edges[(src, dst)] = edges.get((src, dst), Fraction(0)) + q
                        net[iid] = net.get(iid, Fraction(0)) + sign * q

        items = set(net)
        changed = True                          # 收缩:恰好一进一出的零净量中间品
        while changed:
            changed = False
            for i in sorted(items):
                if net.get(i) != 0:
                    continue
                ins = [(s, d) for (s, d) in edges if d == "I_" + i and s.startswith("R_")]
                outs = [(s, d) for (s, d) in edges if s == "I_" + i and d.startswith("R_")]
                if len(ins) != 1 or len(outs) != 1:
                    continue
                rin, rout = ins[0][0], outs[0][1]
                through = edges[outs[0]]
                del edges[ins[0]], edges[outs[0]]
                items.discard(i)
                edges[(rin, rout)] = edges.get((rin, rout), Fraction(0)) + through
                changed = True
                break

        lines = ["flowchart LR"]
        for i in sorted(items):
            n_i = net.get(i, Fraction(0))
            if n_i < 0:
                lines.append(f'  I_{i}(["{names[i]} ×{fmt(-n_i)}{unit}"])')
            elif n_i > 0:
                lines.append(f'  I_{i}[["{names[i]} ×{fmt(n_i)}{unit}"]]')
            else:
                lines.append(f'  I_{i}["{names[i]}"]')
        for rid in sorted(self.counts):
            rec = catalog[rid]
            g = groups[rec["machineId"]]
            label = f"{g.name}·{rec.get('formulaDesc') or rid}<br/>×{fmt(self.counts[rid])}{unit}"
            if env := GAS_ENV_NAMES.get(int(rec.get("gasEnv") or 0)):
                label += f"({env})"
            lines.append(f'  R_{rid}["{label}"]')
        for (s, d), q in sorted(edges.items()):
            lines.append(f'  {s} -->|"×{fmt(q)}"| {d}')
        return "\n".join(lines)

    def _full_report(self) -> str:
        """全量映射:机器清单/配方明细/警告区(无输入的参考视图)。"""
        mpv = self.mpv
        result = self.check()
        groups = machine_groups()
        power = machine_power()
        machine_recipes = all_recipes()["machine"]
        env_all = [r for r in machine_recipes if int(r.get("gasEnv") or 0)]
        lines: list[str] = []

        # ---- 概览与口径
        lines.append("# 配方 → 机器映射 · 机器维度视图")
        lines.append("")
        lines.append(f"- 机器配方 {len(machine_recipes)} 条、机器 {len(groups)} 台;手工 "
                     f"{len(all_recipes()['manual'])} 条、飞船 {len(all_recipes()['spaceship'])} 条"
                     "(伪设施,见口径)")
        env_stat = "、".join(f"{GAS_ENV_NAMES[e]} {n}" for e, n in
                             sorted(_count_by(env_all, lambda r: int(r["gasEnv"])).items()))
        lines.append(f"- 气体环境配方 {len(env_all)} 条({env_stat});转化机维持气体 "
                     f"{len(MACHINE_UPKEEP)} 台({'、'.join(name_of(g) for g in MACHINE_UPKEEP.values())})")
        if power:
            total = sum(power.get(mid, 0) for mid in groups)
            lines.append(f"- 机器功耗合计 {total}(FactoryBuildingTable.powerConsume,"
                         "与 JamboChen 人工精校逐台一致)")
        else:
            lines.append("- 机器功耗未建模(sources/ 未克隆,数据集中无机器功耗字段;不硬编数值)")
        lines.append(f"- 供电与环境**只警告不求解**;散布机/热能池台数不做推导,"
                     f"以 --alloc 手动输入为准(一台{VAPORIZER_NAME}最多覆盖 {mpv} 台"
                     "同环境设备,--mpv 可调)")
        lines += [
            "",
            "口径:",
            "- 并发:普通机器 1 配方/台;"
            + "、".join(f"{groups[m].name} {s} 槽" for m, s in MACHINE_SLOTS.items())
            + "可并发(槽位为玩家口径,源表无字段);不满速沿用求解器口径——"
              "功耗/维持/覆盖按整台全额,不按占空比折减",
            "- 手工/飞船无 machineId,归入伪设施列于清单后(飞船 ingredients 恒空 = 定时产出)",
            "- 供电:热能池燃料口径(台数以 --alloc 手动输入,供给 = Σ 燃料 fuel.power × 台数;"
              "FactoryPowerStationTable.powerProvide=150 不采用);燃料/环境气体/维持气体计入消耗侧",
            "- 明确不做:电力/环境求解、机器数量上限约束、求解器改动(todo 另行跟踪)",
            "",
        ]

        # ---- 机器清单
        lines.append("## 机器清单")
        lines.append("")
        lines.append("| 机器 | machineId | 配方数 | 并发 | 环境配方 | 维持 | 功耗 | 产物概览 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for mid, g in groups.items():
            envs = sorted({int(r.get("gasEnv") or 0) for r in g.env_recipes} - {0})
            env_cell = "、".join(GAS_ENV_NAMES[e] for e in envs) if envs else "—"
            upkeep = f"{name_of(g.upkeep_gas)} 6/min" if g.upkeep_gas else "—"
            pw = str(power[mid]) if mid in power else ("—" if power else "未建模")
            slots = f"{g.slots} 槽" if g.slots > 1 else "1"
            lines.append(f"| {g.name} | {mid} | {len(g.recipes)} | {slots} | {env_cell} | {upkeep} "
                         f"| {pw} | {_products_overview(g.product_names)} |")
        lines.append("")

        # ---- 配方明细
        lines.append("## 配方明细")
        lines.append("")
        for mid, g in groups.items():
            lines.append(f"### {g.name} {mid} · {len(g.recipes)} 条(并发 {g.slots})")
            lines.append("")
            lines.append("| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |")
            lines.append("|---|---|---|---|---|---|---|")
            for r in g.recipes:
                env = GAS_ENV_NAMES.get(int(r.get("gasEnv") or 0), "—")
                mc = r.get("machineConsume") or {}
                upkeep_cell = f"{mc.get('consumeItemName')} {mc.get('consumeRate')}/min" if mc else "—"
                lines.append(f"| {r['id']} | {r.get('formulaDesc') or '—'} "
                             f"| {_sides_str(r.get('outcomes', []))} "
                             f"| {_sides_str(r.get('ingredients', []))} "
                             f"| {r.get('craftTimeSec')} | {env} | {upkeep_cell} |")
            lines.append("")
        for station in ("manual", "spaceship"):
            recipes = all_recipes()[station]
            lines.append(f"### {PSEUDO_FACILITIES[station]}({station} 站点,{len(recipes)} 条;"
                         "伪设施,无 machineId,不进容量警告)")
            lines.append("")
            lines.append("| 配方 | 名称 | 产物 | 原料 |")
            lines.append("|---|---|---|---|")
            for r in recipes:
                lines.append(f"| {r['id']} | {_recipe_label(r)} "
                             f"| {_sides_str(r.get('outcomes', []))} "
                             f"| {_sides_str(r.get('ingredients', []))} |")
            lines.append("")

        # ---- 警告:气体环境
        lines.append(f"## ⚠ 警告 · 气体环境(gasEnv ≠ 0,需{VAPORIZER_NAME}供气)")
        lines.append("")
        if env_all:
            lines.append(f"以下 {len(env_all)} 条配方需对应气体环境;一台散布机 6/min,"
                         f"最多覆盖 {mpv} 台同环境设备(JamboChen 口径:13×13 光环最佳填充):")
            lines.append("")
            lines.append("| 配方 | 机器 | 环境 | 供气气体 |")
            lines.append("|---|---|---|---|")
            for r in sorted(env_all, key=lambda r: (int(r["gasEnv"]), r["id"])):
                e = int(r["gasEnv"])
                pair = GAS_ENV_PROVIDERS.get(e)
                gas = name_of(pair[0]) if pair else "?"
                lines.append(f"| {r['id']} | {r.get('machineName')} | {GAS_ENV_NAMES[e]} | {gas} |")
        else:
            lines.append("(当前数据无 gasEnv ≠ 0 的配方)")
        lines.append("")

        # ---- 警告:转化机维持气体
        lines.append("## ⚠ 警告 · 转化机维持气体")
        lines.append("")
        mc_count = sum(1 for r in machine_recipes if r.get("machineConsume"))
        lines.append("转化机运行需持续通入息壤系气体 6/min/台、上限 30"
                     f"(MACHINE_UPKEEP;数据集 machineConsume {mc_count} 条佐证):")
        lines.append("")
        lines.append("| 机器 | machineId | 维持气体 | 速率/台 | 上限 | 配方数 |")
        lines.append("|---|---|---|---|---|---|")
        for mid, gas in sorted(MACHINE_UPKEEP.items()):
            ug = groups.get(mid)
            if ug:
                lines.append(f"| {ug.name} | {mid} | {name_of(gas)} | 6/min | {UPKEEP_RATE_CAP} "
                             f"| {len(ug.recipes)} |")
        lines.append("")

        # ---- 警告:供电
        lines.append("## ⚠ 警告 · 供电(燃料口径,不做供需求解)")
        lines.append("")
        if power:
            tiers = _count_by(list(groups), lambda mid: power.get(mid, 0))
            lines.append("机器功耗(FactoryBuildingTable.powerConsume,needPower 过滤):")
            lines.append("")
            lines.append("| 功耗 | 机器数 | 机器 |")
            lines.append("|---|---|---|")
            for pw in sorted(tiers):
                names = "、".join(groups[m].name for m in groups if power.get(m) == pw)
                lines.append(f"| {pw} | {tiers[pw]} | {names} |")
            lines.append("")
        else:
            lines.append("机器功耗未建模:sources/ 未克隆(FactoryBuildingTable 不可读),"
                         "数据集中亦无机器功耗字段——不硬编数值;克隆后重跑即可列出。")
            lines.append("")
        fuels = sorted(fuel_catalog().items(), key=lambda kv: kv[1]["power"])
        lines.append(f"发电燃料参考(热能池燃料口径;{POWER_STATION_ID} 的 "
                     "FactoryPowerStationTable.powerProvide=150 不采用):")
        lines.append("")
        lines.append("| 燃料 | id | 功率 | 燃烧时长(s) | 消耗(件/min/台) |")
        lines.append("|---|---|---|---|---|")
        for fid, info in fuels:
            burn = f"{info['burn_sec']}" if info["burn_sec"] else "未建模"
            rate = f"{float(Fraction(60, info['burn_sec'])):g}" if info["burn_sec"] else "—"
            lines.append(f"| {info['name']} | {fid} | {info['power']} | {burn} | {rate} |")
        lines.append("")
        lines.append("注:源矿功率密度过低,JamboChen 产线计算刻意排除,仅列参考。")
        lines.append("")

        # ---- 警告:容量校验
        lines.append("## ⚠ 警告 · 容量校验(--solve / --alloc 输入;只警告不求解)")
        lines.append("")
        if result.estimate:
            lines.append(f"全量估算(未指定 --solve/--alloc):按 {len(groups)} 台机器各 1 台计,"
                         "只列需求,不判不足。")
            lines.append("")
        if self.result is not None:
            mode = "速率(per_min)" if self.per_min else "有限总量(--total)"
            lines.append(f"接入求解平面解:{len(self.counts)} 条机器配方({mode}口径)。")
            lines.append("")
        active = [r for r in result.rows if r.owned or r.occupied or r.duty_total]
        if active and not result.estimate:
            lines.append("| 机器 | 并发 | Σ占空比 | 需台数(槽位口径) | 需台数(求解器口径) | 已分配 | 占用 |")
            lines.append("|---|---|---|---|---|---|---|")
            for mrow in active:
                duty = _fmt_pct(mrow.duty_total) if mrow.duty_total is not None else "—"
                lines.append(f"| {mrow.group.name} | {mrow.group.slots} | {duty} | {mrow.needed or '—'} "
                             f"| {mrow.needed_solver or '—'} | {mrow.owned} | {mrow.occupied} |")
            lines.append("")
        if result.notes:
            lines += [f"- {n}" for n in result.notes]
            lines.append("")
        if result.consumption:
            lines.append("消耗侧(燃料/气体,整台全额口径):")
            lines += [f"- {c}" for c in result.consumption]
            lines.append("")
        if result.warnings:
            lines += [*result.warnings, ""]
        else:
            lines.append("(无容量警告)")
            lines.append("")
        return "\n".join(lines)


# ---------------------------------------------------------------- 报告辅助
def _recipe_label(r: dict) -> str:
    """配方展示名:机器 formulaDesc / 手工 name / 飞船 showingName,兜底 id。"""
    return r.get("name") or r.get("formulaDesc") or r.get("showingName") or r["id"]


def _sides_str(side: list) -> str:
    """[{group:[{id,name,count}]}] → 摊平的 A×2+B×1(同组与跨组均为 AND 消耗,
    与 recipe_calc 口径一致;空侧 = (无),飞船定时产出)。"""
    items = [(it.get("name") or it.get("id") or "?", it.get("count", 0))
             for g in side for it in g.get("group", [])]
    return "+".join(f"{n}×{c}" for n, c in items) or "(无)"


def _products_overview(names: list[str], limit: int = 2) -> str:
    if len(names) <= limit:
        return "、".join(names) or "—"
    return f"{'、'.join(names[:limit])} 等 {len(names)} 种"


def _count_by(items: list, key) -> dict:
    out: dict = {}
    for it in items:
        k = key(it)
        out[k] = out.get(k, 0) + 1
    return out


# ---------------------------------------------------------------- CLI
def load_solve(path: str, per_min: bool = True, alloc: Allocation | None = None,
               mpv: int = MACHINES_PER_VAPORIZER) -> MachineMap:
    """读取 SolveResult JSON(文件或 '-' = stdin)→ MachineMap。

    JSON 为 SolveResult.to_json() 格式(recipe 子命令 --solve-out 产出),
    取代旧版 recipe --json(to_dict 子集)的传输格式。
    """
    from analysis.solvers import SolveResult  # 惰性导入:不带 --solve 不加载求解器(z3)
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    except OSError as e:
        sys.exit(f"--solve 读取失败:{path!r}({e})")
    try:
        result = SolveResult.from_json(text)
    except ValueError as e:
        sys.exit(f"--solve 不是合法的 SolveResult JSON:{e};"
                 "应由 --solve-out 或 SolveResult.to_json() 产出")
    return MachineMap(result=result, per_min=per_min, alloc=alloc, mpv=mpv)


def main(solve_path: str | None = None, allocs: list[str] | None = None,
         mpv: int = MACHINES_PER_VAPORIZER, per_min: bool = True) -> None:
    """CLI 入口:enddata analysis machine → reports/machine-map.md + 控制台摘要。"""
    if not all_recipes()["machine"]:
        sys.exit("data/recipes/machine 数据集缺失:请先运行 poetry run enddata collection recipes")
    if mpv <= 0:
        sys.exit(f"--mpv 须为正整数,收到:{mpv}")
    alloc = parse_alloc(allocs or [])
    view = (load_solve(solve_path, per_min=per_min, alloc=alloc, mpv=mpv)
            if solve_path else MachineMap(per_min=per_min, alloc=alloc, mpv=mpv))
    result = view.check()
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(view.report(), encoding="utf-8")
    print(f"配方 → 机器映射 → {REPORT_PATH}")
    if view.result is not None:
        mode = "速率" if view.per_min else "有限总量"
        print(f"  接入求解平面解:{len(view.counts)} 条机器配方({mode}口径)")
    for note in result.notes:
        print(f"  · {note}")
    for w in result.warnings:
        print(w)
    if not result.warnings:
        print("  无容量警告(供电与环境只警告,不求解)")
