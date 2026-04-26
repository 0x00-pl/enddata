"""machine_map 测试:映射分组 / MachineMap(SolveResult 直入)/ 平面解序列化 /
占用推导 / 容量校验 / 报告生成。

集成式测试,直读真实数据集 data/recipes(缺失即失败——仓库既定口径);
求解接入以 SolveRequest 直驱 Z3Solver 得到平面解,经 MachineMap 类接口
消费;跨进程传输用 SolveResult.to_json/from_json(recipe --solve-out 产出)。
功耗相关断言按 sources/ 是否在场分支(缺克隆时降级未建模)。

运行:poetry run pytest tests/test_machine_map.py -q
"""

from __future__ import annotations

import json
import math
from fractions import Fraction

import pytest

from analysis import machine_map as mm
from analysis.recipe_calc import load_recipes, resolve_item
from analysis.solvers import SolveRequest, SolveResult
from analysis.solvers.z3 import Z3Solver
from tools.datasource import FetchError


def _solve(targets: dict[str, Fraction]) -> SolveResult:
    """SolveRequest 直驱求解器(不经 FlowGraph 渲染层),返回平面解。"""
    return Z3Solver(load_recipes()).solve(SolveRequest(targets=targets))


def _sources_present() -> bool:
    """功耗/燃料原始表是否可读(sources/ 已克隆)。"""
    try:
        mm.load_table("FactoryBuildingTable")
    except (FetchError, OSError):
        return False
    return True


# ---------------------------------------------------------------- 映射分组
def test_machine_groups():
    """18 台机器、317 条机器配方;facility 恒等于 machineId,组名一致。"""
    groups = mm.machine_groups()
    assert len(groups) == 18
    assert sum(len(g.recipes) for g in groups.values()) == 317
    counts = {mid: len(g.recipes) for mid, g in groups.items()}
    assert counts["filling_powder_mc_1"] == 81
    assert counts["dismantler_1"] == 75
    assert counts["mix_pool_1"] == 8 and counts["mix_pool_2"] == 8
    for g in groups.values():
        assert all(r["facility"] == g.machine_id for r in g.recipes)
        assert all(r["machineName"] == g.name for r in g.recipes)


def test_pseudo_facilities():
    """手工 102 / 飞船 8(ingredients 恒空 = 定时产出),均无 machineId。"""
    all_recipes = mm.all_recipes()
    assert len(all_recipes["manual"]) == 102
    assert len(all_recipes["spaceship"]) == 8
    assert all(r["ingredients"] == [] for r in all_recipes["spaceship"])
    assert all(not r.get("machineId") for r in all_recipes["manual"] + all_recipes["spaceship"])


def test_slots_and_concurrency_caps():
    """并发上限:普通机器 1,反应池 5 槽、扩容反应池 8 槽(用户口径常量)。"""
    groups = mm.machine_groups()
    assert groups["mix_pool_1"].slots == 5
    assert groups["mix_pool_2"].slots == 8
    assert all(g.slots == 1 for mid, g in groups.items() if mid not in mm.MACHINE_SLOTS)


def test_gas_env_and_upkeep_facts():
    """gasEnv≠0 恰 5 条(稳定 4、酸性 1);machineConsume 24 条与 MACHINE_UPKEEP 一致。"""
    machine_recipes = mm.all_recipes()["machine"]
    env_all = [r for r in machine_recipes if r["gasEnv"]]
    assert {r["id"] for r in env_all} == {
        "gas_reactor_activity_copper_poly_gas_1", "gas_reactor_gas_copper_enr2_1",
        "liquid_purifier_gas_copper_enr_2", "liquid_purifier_gas_xiranite_enr_2",
        "xiranite_oven_xiranite_powder_2"}
    assert sum(1 for r in env_all if r["gasEnv"] == 1) == 4
    assert sum(1 for r in env_all if r["gasEnv"] == 3) == 1
    mc = [r for r in machine_recipes if r.get("machineConsume")]
    assert len(mc) == 24
    assert {r["machineId"] for r in mc} == set(mm.MACHINE_UPKEEP)
    assert all(r["machineConsume"]["consumeItem"] == mm.MACHINE_UPKEEP[r["machineId"]] for r in mc)


# ---------------------------------------------------------------- 功耗与燃料
def test_power_source():
    """FactoryBuildingTable 功耗:18/18 覆盖、抽样值与合计 590;缺 sources 降级空 dict。"""
    power = mm.machine_power()
    if not _sources_present():
        assert power == {}                       # 降级:报告写「功耗未建模」,不硬编数值
        return
    assert power["furnance_1"] == 5 and power["grinder_1"] == 5
    assert power["mix_pool_2"] == 100 and power["transmuter_1"] == 50
    assert power["tools_assebling_mc_1"] == 20
    assert set(mm.machine_groups()) <= set(power)
    assert sum(power[m] for m in mm.machine_groups()) == 590


def test_fuel_catalog():
    """燃料目录 6 种:电池 220~3200、源矿 50;燃烧时长仅 sources 可得(40s/8s)。"""
    catalog = mm.fuel_catalog()
    assert len(catalog) == 6
    assert catalog["item_proc_battery_1"]["power"] == 220
    assert catalog["item_proc_battery_5"]["power"] == 3200
    assert catalog["item_originium_ore"]["power"] == 50
    if mm._fuel_source_table():
        assert catalog["item_proc_battery_1"]["burn_sec"] == 40      # → 1.5 件/min
        assert catalog["item_originium_ore"]["burn_sec"] == 8


# ---------------------------------------------------------------- 预分配解析
def test_parse_alloc_forms():
    """机器名/id、占空比三形式(小数/分数/百分数)、多实例、散布机/热能池、燃料按名合并。"""
    alloc = mm.parse_alloc([
        "精炼炉=furnance_iron_nugget_1:0.5+furnance_copper_nugget_1:50%",
        "furnance_1=furnance_copper_nugget_1:1/2",
        "气体散布机=2",
        "热能池=item_proc_battery_1",
        "热能池=低容谷地电池:2",
    ])
    assert len(alloc.instances["furnance_1"]) == 2          # 两条 = 两台实例
    assert alloc.instances["furnance_1"][0]["furnance_iron_nugget_1"] == Fraction(1, 2)
    assert alloc.instances["furnance_1"][0]["furnance_copper_nugget_1"] == Fraction(1, 2)
    assert alloc.instances["furnance_1"][1]["furnance_copper_nugget_1"] == Fraction(1, 2)
    assert alloc.vaporizers == 2
    assert alloc.banks == {"item_proc_battery_1": 3}        # id 与中文名指同一燃料,台数合并


def test_parse_alloc_errors():
    """未知机器/配方不属于该机器/占空比越界或缺失/未知燃料 → SystemExit 带候选。"""
    for bad in [
        "反应堆=1:1",                                        # 未知机器
        "精炼炉=pool_xiranite_poly_1:0.5",                    # 配方不属于精炼炉
        "精炼炉=furnance_iron_nugget_1:1.5",                  # 占空比 > 1
        "精炼炉=furnance_iron_nugget_1:0",                    # 占空比 ≤ 0
        "精炼炉=furnance_iron_nugget_1",                      # 缺占空比
        "热能池=item_none",                                   # 未知燃料
        "气体散布机=x",                                       # 台数非整数
        "精炼炉:0.5",                                         # 缺 =
    ]:
        with pytest.raises(SystemExit):
            mm.parse_alloc([bad])


# ---------------------------------------------------------------- 求解接入与序列化
def test_solve_result_json():
    """SolveResult JSON 往返:分数精确、crafts 按 id 排序;坏输入 ValueError。"""
    res = SolveResult(crafts={"b": Fraction(1, 3), "a": Fraction(60)}, strict_ok=True)
    assert json.loads(res.to_json()) == {"strict_ok": True,
                                         "crafts": {"a": "60", "b": "1/3"}}
    assert SolveResult.from_json(res.to_json()) == res
    for bad in ["not json", "{}", '{"crafts": []}',
                '{"crafts": {"r": "x"}, "strict_ok": true}']:
        with pytest.raises(ValueError):
            SolveResult.from_json(bad)


def test_solve_input_edges():
    """MachineMap 直入平面解:有限总量口径 / 手工配方跳过 / 未知配方报错。"""
    res = SolveResult(crafts={"furnance_iron_nugget_1": Fraction(10),
                              "item_device_xiranite_nexus_3": Fraction(1)}, strict_ok=True)
    view = mm.MachineMap(result=res, per_min=False)
    assert view.counts == {"furnance_iron_nugget_1": Fraction(10)}   # 只留机器配方
    assert view.skipped == ("item_device_xiranite_nexus_3",)         # 手工配方跳过
    static = view.check()
    assert any("有限总量口径" in n for n in static.notes)
    assert any("跳过 1 条手工/飞船配方" in n for n in static.notes)
    with pytest.raises(SystemExit):
        mm.MachineMap(result=SolveResult(crafts={"nope": Fraction(1)}, strict_ok=True))


def test_solve_transport_e2e(tmp_path, capsys):
    """跨进程链路:recipe --solve-out 产出 SolveResult JSON → load_solve 读回。"""
    from analysis import recipe_calc
    out = tmp_path / "solve.json"
    recipe_calc.main(item="分离芯", qty="60/min", solve_out=str(out))
    assert "SolveResult JSON" in capsys.readouterr().out
    view = mm.load_solve(str(out))
    assert view.result is not None and view.result.strict_ok
    assert "tools_proc_filter_core_2" in view.counts
    assert any("机器需求" in n for n in view.check().notes)
    with pytest.raises(SystemExit):
        mm.load_solve(str(tmp_path / "none.json"))
    bad = tmp_path / "bad.json"
    bad.write_text('{"target": {"per_min": true}, "crafts": []}', encoding="utf-8")
    with pytest.raises(SystemExit):        # 旧版 to_dict 子集格式已弃用
        mm.load_solve(str(bad))


def test_solve_roundtrip():
    """SolveResult 直入:推导台数与求解器口径(Σ per-recipe ceil)逐台一致;
    单配方机器两口径相同。"""
    tid, _ = resolve_item("分离芯")
    res = _solve({tid: Fraction(60)})
    result = mm.MachineMap(result=res).check()          # per_min 默认速率口径
    # 求解器口径对照:per-recipe ceil(速率 × 耗时 ÷ 60)按机器求和
    expected: dict[str, int] = {}
    for rid, n in res.crafts.items():
        r = mm.recipe_catalog()[rid]
        if r.get("station") == "machine" and r.get("craftTimeSec"):
            mid = r["machineId"]
            expected[mid] = expected.get(mid, 0) + math.ceil(
                n * Fraction(str(r["craftTimeSec"])) / 60)
    ours = {row.group.machine_id: row.needed_solver for row in result.rows if row.needed_solver}
    assert ours == expected
    row = {row.group.machine_id: row for row in result.rows}["furnance_1"]
    assert row.duty_total == Fraction(2)                    # 60/min × 2s ÷ 60
    assert row.needed == row.needed_solver                  # 单配方机器:两口径一致


# ---------------------------------------------------------------- 端到端
def test_battery_e2e():
    """端到端:中容武陵电池(item_proc_battery_5)60/min 配方求解 → 机器分配。

    全链对拍:recipe_calc 真实求解得平面解(SolveResult)→ MachineMap 直入 →
    check() 推导。覆盖:配方链(11 条机器配方,电池本体在封装机)、
    单配方机器两口径一致、反应池/扩容反应池槽位摊薄、转化机维持超上限、
    整台全额功耗,以及用产物自身作热能池燃料的供电校验与 --alloc 叠加。
    """
    tid, _ = resolve_item("中容武陵电池")
    assert tid == "item_proc_battery_5"
    res = _solve({tid: Fraction(60)})
    assert res.strict_ok

    # 配方计算:11 条机器配方;电池本体 60 次/min 在封装机,链路经粉碎/精炼/研磨等
    view = mm.MachineMap(result=res)
    assert len(view.counts) == 11
    assert view.counts["tools_proc_battery_5_1"] == 60
    assert not view.skipped

    # 机器分配:单配方/共机不摊薄的机器两口径一致,反应池按槽位摊薄
    result = view.check()
    by_mid = {r.group.machine_id: r for r in result.rows}
    assert by_mid["tools_assebling_mc_1"].needed == 10          # 60/min × 10s ÷ 60
    assert by_mid["furnance_1"].needed == 16                    # 6 + 10,两配方共机求和
    assert by_mid["grinder_1"].needed == 104                    # 10 + 80 + 14(33.3% 不满速向上取整)
    assert by_mid["transmuter_1"].needed == 20
    assert by_mid["mix_pool_1"].needed == 4                     # Σ占空比 16 ÷ 5 槽
    assert by_mid["mix_pool_1"].needed_solver == 16             # 求解器口径不做槽位摊薄
    assert by_mid["mix_pool_2"].needed == 2                     # Σ占空比 10 ÷ 8 槽
    assert not result.env_devices                                # 该链路无 gasEnv 配方
    assert any("超上限" in w and "120/min" in w for w in result.warnings)   # 20 台 × 6 > 30
    if mm.machine_power():
        assert result.power_demand == 4400                      # 16×5+10×20+104×5+20×50+4×50
                                                                # +4×50+2×100+40×50

    # 供电:烧产物自身(中容武陵电池 ×2 = 6400)覆盖 4400,不足告警消失
    bank = mm.MachineMap(result=res, alloc=mm.parse_alloc(
        ["热能池=item_proc_battery_5:2"])).check()
    assert bank.supply == 6400
    assert not any("供电不足" in w for w in bank.warnings)
    if mm._fuel_source_table():
        assert any("中容武陵电池" in c and "3/min" in c for c in bank.consumption)  # 2 × 60/40

    # --alloc 叠加:再手工分配 1 台封装机(100% 占空比)→ 需 11 台、已配 1 台
    mixed = mm.MachineMap(result=res, alloc=mm.parse_alloc(
        ["封装机=tools_proc_battery_5_1:1.0"])).check()
    row = {r.group.machine_id: r for r in mixed.rows}["tools_assebling_mc_1"]
    assert row.needed == 11 and row.owned == 1
    assert any("封装机" in w and "缺 10 台" in w for w in mixed.warnings)


def test_battery_constrained_e2e():
    """端到端(约束版,即 README 示例):中容武陵电池 12/min
    --usage-max 息壤气=0 --have 息壤——息壤气禁外购、息壤(游戏物品,
    id = item_xiranite_powder)改外部投料,求解器换路收敛:11 条机器配方,
    天有洪炉/碳块/转化机支线退出,无气体环境需求;热能池烧产物自身 3200 ≥ 815。"""
    tid, _ = resolve_item("中容武陵电池")
    xiranite, _ = resolve_item("息壤")
    assert xiranite == "item_xiranite_powder"       # 「息壤」即息壤粉;item_xiranite 是壤晶
    request = SolveRequest(
        targets={tid: Fraction(12)},
        available={xiranite},                           # --have 息壤(外部投料)
        usage_max={"item_gas_xiranite": Fraction(0)})   # --usage-max 息壤气=0
    res = Z3Solver(load_recipes()).solve(request)
    assert res.strict_ok

    view = mm.MachineMap(result=res)
    assert len(view.counts) == 11
    assert not view.skipped
    assert not any(rid.startswith(("xiranite_oven_", "liquid_transmuter_"))
                   for rid in view.counts)          # 天有洪炉/转化机支线退出
    result = view.check()
    assert result.env_devices == {}                  # 链上无 gasEnv 配方 → 无散布机需求
    by_mid = {r.group.machine_id: r.needed for r in result.rows if r.needed}
    assert by_mid == {"grinder_1": 21, "thickener_1": 8, "furnance_1": 4,
                      "mix_pool_1": 2, "tools_assebling_mc_1": 2,
                      "mix_pool_2": 1, "liquid_purifier_1": 1}
    if mm.machine_power():
        assert result.power_demand == 815            # 21×5+8×50+4×5+2×50+2×20+1×100+1×50
    bank = mm.MachineMap(result=res, alloc=mm.parse_alloc(
        ["热能池=item_proc_battery_5:1"])).check()   # 烧产物自身
    assert bank.supply == 3200
    assert not any("供电不足" in w for w in bank.warnings)
    assert not bank.warnings


# ---------------------------------------------------------------- 容量校验
def test_overload_and_shortage():
    """过载(Σ占空比 > 并发)/ 台数不足 / 环境设备事实 / 占用按整台全额计功耗。

    散布机台数不求解:未手动输入时只报环境设备事实、不告警;输入 1 台且
    --mpv 1 覆盖不了 2 台设备才告警。
    """
    result = mm.MachineMap(alloc=mm.parse_alloc([
        "天有洪炉=xiranite_oven_xiranite_powder_2:1.0+xiranite_oven_xiranite_powder_1:1.0"])).check()
    assert any("机器过载" in w for w in result.warnings)
    assert any("负载需 2 台" in w for w in result.warnings)
    assert result.env_devices == {1: 2}                         # 稳定环境设备 2 台(事实)
    assert not any("散布机" in w for w in result.warnings)      # 未手动输入 → 不判足缺
    assert any("环境设备" in n and "手动输入" in n for n in result.notes)
    if mm.machine_power():
        assert result.power_demand == 100                       # 占用 2 台 × 50,整台全额
    short = mm.MachineMap(alloc=mm.parse_alloc([
        "天有洪炉=xiranite_oven_xiranite_powder_2:1.0+xiranite_oven_xiranite_powder_1:1.0",
        "气体散布机=1"]), mpv=1).check()
    assert any("覆盖不足" in w and "至少需 2 台" in w for w in short.warnings)


def test_vaporizer_manual_coverage():
    """散布机台数手动输入、不做需求求解:5 台稳定环境设备,--mpv 4 下已配
    1 台覆盖不足告警、2 台充足;--mpv 5 时 1 台即够;充足时消耗侧按最小分配列供气。"""
    specs = ["天有洪炉=xiranite_oven_xiranite_powder_2:1.0"] * 3 + [
        "提纯机=liquid_purifier_gas_copper_enr_2:1.0",
        "气体反应炉=gas_reactor_activity_copper_poly_gas_1:1.0"]
    facts = mm.MachineMap(alloc=mm.parse_alloc(specs)).check()
    assert facts.env_devices == {1: 5}
    assert not any("散布机" in w for w in facts.warnings)       # 无输入不告警
    short = mm.MachineMap(alloc=mm.parse_alloc([*specs, "气体散布机=1"]), mpv=4).check()
    assert any("覆盖不足" in w for w in short.warnings)
    ok = mm.MachineMap(alloc=mm.parse_alloc([*specs, "气体散布机=2"]), mpv=4).check()
    assert not any("散布机" in w for w in ok.warnings)
    assert any("覆盖充足" in n for n in ok.notes)
    assert any("稳定环境供气" in c and "12/min" in c for c in ok.consumption)   # 2 台 × 6
    wide = mm.MachineMap(alloc=mm.parse_alloc([*specs, "气体散布机=1"]), mpv=5).check()
    assert not any("散布机" in w for w in wide.warnings)


def test_pool_slot_dilution():
    """反应池 5 槽摊薄:Σ占空比 2.6 → 槽位口径 1 台,求解器口径 Σ per-recipe ceil = 5;
    Σ 5.5 > 5 槽 → 过载。"""
    result = mm.MachineMap(alloc=mm.parse_alloc([
        "反应池=pool_xiranite_poly_1:0.9+pool_copper_enr_1:0.3+pool_liquid_copper_1:0.4"
        "+pool_liquid_plant_grass_1_1:0.5+pool_liquid_plant_grass_2_1:0.5"])).check()
    row = {r.group.machine_id: r for r in result.rows}["mix_pool_1"]
    assert row.duty_total == Fraction(13, 5)
    assert row.needed == 1 and row.needed_solver == 5
    assert not any("过载" in w for w in result.warnings)
    over = mm.MachineMap(alloc=mm.parse_alloc([
        "反应池=pool_xiranite_poly_1:1.0+pool_copper_enr_1:1.0+pool_liquid_copper_1:1.0"
        "+pool_liquid_plant_grass_1_1:1.0+pool_liquid_plant_grass_2_1:1.0"
        "+pool_xiranite_poly_1:0.5"])).check()
    assert any("机器过载" in w for w in over.warnings)


def test_power_balance_and_upkeep_cap():
    """热能池足缺(300 vs 220/1100)与转化机维持超上限(6 台 × 6 = 36 > 30)。"""
    transmuters = ["液气转化机=" + rid + ":1.0" for rid in (
        "liquid_transmuter_1_gas_gas_water_1", "liquid_transmuter_1_liquid_liquid_water_1",
        "liquid_transmuter_1_gas_gas_acid_1", "liquid_transmuter_1_liquid_liquid_acid_1",
        "liquid_transmuter_1_gas_gas_xiranite_1", "liquid_transmuter_1_liquid_liquid_xiranite_1")]
    short = mm.MachineMap(alloc=mm.parse_alloc(
        [*transmuters, "热能池=item_proc_battery_1"])).check()
    assert any("超上限" in w and "36/min" in w for w in short.warnings)   # 不依赖功耗数据
    enough = mm.MachineMap(alloc=mm.parse_alloc(
        [*transmuters, "热能池=item_proc_battery_3"])).check()
    assert enough.supply == 1100
    assert any("超上限" in w for w in enough.warnings)      # 维持超上限与供电无关,两案都在
    if mm.machine_power():
        assert short.power_demand == 300                                  # 6 台 × 50
        assert any("供电不足" in w and "缺 80" in w for w in short.warnings)
        assert not any("供电不足" in w for w in enough.warnings)


def test_full_machine_rate():
    """不满速整台全额:0.3 占空比功耗仍按 1 台满额计(与求解器口径一致)。"""
    result = mm.MachineMap(alloc=mm.parse_alloc(["精炼炉=furnance_iron_nugget_1:30%"])).check()
    if mm.machine_power():
        assert result.power_demand == 5


def test_estimate_mode():
    """全量估算(无 --solve/--alloc):18 台各 1,只列需求事实不判不足——
    环境设备 3+1 台、功耗 590;不输出「需散布机/按燃料需热能池 N 台」的求解估算。"""
    result = mm.MachineMap().check()
    assert result.estimate
    assert all(r.owned == 1 and r.occupied == 1 for r in result.rows)
    assert result.env_devices == {1: 3, 3: 1}       # 稳定 3 台设备、酸性 1 台(事实)
    assert not result.warnings
    assert any("环境设备" in n for n in result.notes)
    assert not any("至少需" in n or "按燃料需" in n for n in result.notes)   # 台数不求解
    if mm.machine_power():
        assert result.power_demand == 590
        assert any("供电需求 590" in n for n in result.notes)


# ---------------------------------------------------------------- 报告与入口
def test_build_report_sections():
    """报告分模式:无输入 = 全量映射(机器清单/配方明细/警告区);
    带输入 = 精简方案视图(占用表 + 链上配方,不含全量清单)。"""
    view = mm.MachineMap()
    assert view.check().estimate
    report = view.report()
    for section in ["# 配方 → 机器映射", "## 机器清单", "## 配方明细",
                    "⚠ 警告 · 气体环境", "⚠ 警告 · 转化机维持气体",
                    "⚠ 警告 · 供电", "⚠ 警告 · 容量校验"]:
        assert section in report
    for g in mm.machine_groups().values():
        assert g.name in report
    assert "手工" in report and "飞船" in report
    assert "5 槽" in report and "8 槽" in report
    if not mm.machine_power():
        assert "功耗未建模" in report


def test_plan_report_compact():
    """方案视图:带 --solve 时精简——含占用表与链上配方,不含全量清单/明细,
    且不重复输出「机器需求」行(占用表已给台数)。"""
    tid, _ = resolve_item("分离芯")
    res = _solve({tid: Fraction(60)})
    report = mm.MachineMap(result=res).report()
    assert "方案视图" in report
    assert "## 机器占用" in report and "链上配方明细" in report
    assert "| 配方 | 描述 | 机器 | 速率 | 占空比 | 原料 | 产物 | 环境 |" in report
    assert "furnance_copper_nugget_1" in report          # 链上配方在列
    assert "赤铜矿×1" in report                           # 原料/产物摊平展示
    assert "## 产线图(mermaid)" in report
    assert "flowchart LR" in report and "R_furnance_copper_nugget_1" in report
    assert "I_item_copper_ore([" in report                # 外部需求源节点(圆角)
    assert "## 机器清单" not in report                   # 不输出 18 台全量清单
    assert "### 灌装机" not in report                    # 不含全量配方明细
    assert not any(n.startswith("机器需求") for n in report.splitlines())


def test_main_writes_report(capsys):
    """CLI 入口:落盘 reports/machine-map.md 非空;带预分配时输出供电结论摘要。

    结束时还原入库的报告内容(基准可能是任一模式的快照),pytest 不留浮动。"""
    backup = (mm.REPORT_PATH.read_text(encoding="utf-8")
              if mm.REPORT_PATH.is_file() else None)
    try:
        mm.main()
        assert mm.REPORT_PATH.is_file() and mm.REPORT_PATH.stat().st_size > 0
        mm.main(allocs=["热能池=item_proc_battery_3"])
        out = capsys.readouterr().out
        assert "machine-map.md" in out
    finally:
        if backup is not None:
            mm.REPORT_PATH.write_text(backup, encoding="utf-8")
