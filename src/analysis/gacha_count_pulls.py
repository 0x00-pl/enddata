"""全勤资源供给表:逐版本 × 逐类别的限定抽数,统计口径 = 类别的取舍。

数据 = 社区版本末统计的逐项数字,换算成限定寻访可用的抽数,按版本存为 VersionSupply
对象(SUPPLY):类别 → 限定抽;类别值为 {名称: 限定抽} 时即任务组(如 常驻任务 /
限时任务),条目名记作「组.名称」。基础寻访凭证进不了限定池,不录。改口径不改
数据:VersionSupply 自带各类口径的统计方法(CALIBERS:零氪 / 大小月卡 / 所有 /
常驻任务 / 限时任务 ……),任意取舍用 count(include, exclude)。

入口:enddata analysis gacha_pulls [--caliber 口径] [--include 类别,…] [--exclude 类别,…]
gacha.py 的全勤对照(VERSION_FREE_PULLS / total_pass_pulls)取自本表。
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import ClassVar

JADE_PER_PULL = 500  # 单抽所需嵌晶玉(GachaCharPoolTypeTable.singlePullCostItem)
JADE_PER_STONE = 75  # 1 衍质源石 = 75 嵌晶玉(MoneyExchangeTable)

# 月卡数值(源 = TableCfg;小月卡每日嵌晶玉见 ShopMonthlyPassRewardTable)
PASS_DAILY_CRYSTAL = 200      # 小月卡每日嵌晶玉(200/天)
PASS_DAILY_STONE = 0.4        # 小月卡签到赠源石(个/天;社区统计 12 个/30 天 —— 苏祁风
                              # 8 个/22 天、呆鹅锤子 16 个/42 天、一图流 ⌊12/30×天数⌋;
                              # 静态表仅见每日 200 玉,签到源石未见于表)
PASS_PROTOCOL_REFUND = 36     # 协议定制(大小月卡独有):返还衍质源石×36
# 月卡两类的限定抽:小月卡按天累计,大月卡按版
MONTHLY_CARD_PER_DAY = (PASS_DAILY_CRYSTAL + PASS_DAILY_STONE * JADE_PER_STONE) / JADE_PER_PULL
BIG_MONTHLY_CARD = PASS_PROTOCOL_REFUND * JADE_PER_STONE / JADE_PER_PULL
# 主源逐项图上的月卡 / 大小月卡合计与零氪之差:小月卡 = 天数 × 230 玉(1.6 为
# 9430),大小月卡再 +3305 玉;本表大月卡按协议定制 36 源石 = 5.4 抽计,偏低约
# 1.2 抽/版,差项构成未查明。

CREDIT_SHOP_JADE_PER_DAY = 12.5  # 信用商店回填:主源口径「每两天买一次玉(25)」


def credit_shop(days: int) -> float:
    """信用商店回填(限定抽):主源口径「每两天买一次玉(25)」× 版本天数。"""
    return days * CREDIT_SHOP_JADE_PER_DAY / JADE_PER_PULL


class VersionSupply:
    """一个版本的全勤限定抽数供给。

    days = 版本天数;关键字参数 = 各类别的限定抽,类别须登记在 CATEGORIES。值为
    数值的是普通类别,值为 {名称: 限定抽} 的是任务组(条目名 = 「组.名称」),未给
    的类别按 0 计。月卡 / 大月卡缺省按版本天数推算,显式传入则以传入为准。
    """

    # 类别登记表(顺序 = 表格行序);新类别加一个名字即可,普通类别还是任务组由
    # 录入值的类型决定
    CATEGORIES: ClassVar[tuple[str, ...]] = (
        "日常周常",       # 日常 200 玉/天 + 周常 500 玉/周(RewardTable)
        "通行证",         # 通行证免费档:任务宝箱(主源按 12.25 玉/箱估)
        "常驻任务",       # 任务组:主线 / 支线 / 角色任务等常驻内容
        "限时任务",       # 任务组:活动等限时内容
        "探索",           # 宝箱 / 醚质(图上「宝箱醚质」)
        "基建",           # 地区建设
        "邮件",           # 更新补偿 / 答谢礼(图上「邮箱」)
        "杂项",           # boss / 淤积点首通、简易制作、情报收集等一次性内容
        "信用商店",
        "预热签到",       # 版本预热签到
        "特许凭证",       # 特许寻访凭证,1 张 = 1 抽
        "当期凭证",       # 限时当期凭证:卡池 7 日签到 5 + 集成配额交易 5 / 池
        "未分项",         # 来源只给合计时的余额(见各版本注)
        "月卡",           # 小月卡:每日嵌晶玉 + 签到源石(缺省按天数推算,可录入覆盖)
        "大月卡",         # 协议定制返还源石(缺省按版推算,可录入覆盖)
    )

    def __init__(self, days: int, **categories: float | dict[str, float]) -> None:
        self.days = days
        unknown = categories.keys() - set(self.CATEGORIES)
        if unknown:
            raise ValueError(f"未登记的类别:{'、'.join(sorted(unknown))}")
        self.categories = categories

    def value(self, name: str) -> float | dict[str, float] | None:
        """类别的限定抽(未录 = None);月卡两类未录时给推算值。"""
        if name not in self.categories:
            if name == "月卡":
                return self.days * MONTHLY_CARD_PER_DAY
            if name == "大月卡":
                return BIG_MONTHLY_CARD
        return self.categories.get(name)

    def items(self) -> dict[str, float]:
        """全部条目 → 限定抽(任务组展开为「组.名称」;零值与未录省略)。"""
        out: dict[str, float] = {}
        for name in self.CATEGORIES:
            value = self.value(name)
            if isinstance(value, dict):
                out.update({f"{name}.{k}": v for k, v in value.items() if v})
            elif value:
                out[name] = value
        return out

    def selected(self, *names: str, exclude: Sequence[str] = ()) -> dict[str, float]:
        """按名单挑出的条目 → 限定抽:names 为空 = 全部;名字可写类别(任务组 = 组内
        各项)或「组.名称」;exclude 在其后扣除。名单按全表校验(见 _known_names)。"""
        known = _known_names() | set(self.items())
        unknown = [n for n in (*names, *exclude) if n not in known]
        if unknown:
            raise ValueError(f"未登记的类别:{'、'.join(unknown)}")

        def hit(leaf: str, name: str) -> bool:
            return leaf == name or leaf.startswith(name + ".")

        return {k: v for k, v in self.items().items()
                if (not names or any(hit(k, n) for n in names))
                and not any(hit(k, n) for n in exclude)}

    def count(self, *include: str, exclude: Sequence[str] = ()) -> float:
        """统计限定抽,取舍规则同 selected()。"""
        return sum(self.selected(*include, exclude=exclude).values(), 0.0)

    def zeroed(self, *leaves: str) -> VersionSupply:
        """把若干条目置 0 的副本;名字可写整类或「组.名称」。"""
        cats: dict[str, float | dict[str, float]] = {
            name: dict(value) if isinstance(value, dict) else value
            for name, value in self.categories.items()}
        for leaf in leaves:
            cat, _, item = leaf.partition(".")
            if not item:
                cats[cat] = 0.0
                continue
            group = cats.setdefault(cat, {})
            if not isinstance(group, dict):
                raise ValueError(f"「{leaf}」不是任务组的条目")
            group[item] = 0.0
        return VersionSupply(self.days, **cats)

    # ---- 预设口径:每种口径一个方法;CALIBERS 供按名调用(控制台 --caliber)----
    def total_pulls(self) -> float:
        """所有抽数:全部类别(含月卡、大月卡、信用商店)。"""
        return self.count()

    def f2p_pulls(self) -> float:
        """零氪抽数:所有 − 月卡 − 大月卡 − 信用商店。"""
        return self.count(exclude=("月卡", "大月卡", "信用商店"))

    def pass_pulls(self) -> float:
        """大小月卡抽数:所有 − 信用商店。"""
        return self.count(exclude=("信用商店",))

    def f2p_credit_pulls(self) -> float:
        """零氪(含信用商店)抽数:所有 − 月卡 − 大月卡。"""
        return self.count(exclude=("月卡", "大月卡"))

    def permanent_pulls(self) -> float:
        """常驻抽数:常驻任务各项之和。"""
        return self.count("常驻任务")

    def limited_pulls(self) -> float:
        """限时抽数:限时任务各项之和。"""
        return self.count("限时任务")

    CALIBERS: ClassVar[dict[str, Callable[[VersionSupply], float]]] = {
        "零氪": f2p_pulls,
        "大小月卡": pass_pulls,
        "零氪+信用商店": f2p_credit_pulls,
        "所有": total_pulls,
        "常驻任务": permanent_pulls,
        "限时任务": limited_pulls,
    }

    def included(self, caliber: str) -> dict[str, float]:
        """某口径计入的条目:逐条试探 —— 把该条目置 0 后口径的抽数变小,即计入。"""
        method = self.CALIBERS[caliber]
        return {k: v for k, v in self.items().items()
                if method(self.zeroed(k)) < method(self) - 1e-9}

    def picked(self, caliber: str | None = None, *, include: Sequence[str] = (),
               exclude: Sequence[str] = ()) -> dict[str, float]:
        """口径再加临时取舍后计入的条目:预设口径计入的条目(缺省 = 所有)→ 加
        include → 减 exclude。"""
        base = self.included(caliber) if caliber else self.items()
        added = self.selected(*include) if include else {}
        removed = self.selected(*exclude) if exclude else {}
        return {k: v for k, v in {**base, **added}.items() if k not in removed}


# ---------------------------------------------------------------- 供给表
# 版本天数 = 相邻官方维护日之差(均周四 12:00 前后停机,UTC+8):开服 2026-01-22、
# 新潮起,故渊离 03-12、春晓时 04-17、寻遗散记 06-05、向渊行 07-16、雪凇幽梦
# 09-02、丹青渡 10-15、穿越甚大蘑境与你相逢 11-25;最新版本 1.7 的 42 天为预估
# (2027-01-06 结束)。小版本号不单列:1.5 的下半更新(09-24,「绚丽异彩」重构寻访
# 开启)并入 1.5,卡池入 gacha.POOLS["1.5"]、福利入 SUPPLY["1.5"]。
#
# 主源 = B 站「莫要轻言旦古」的版本末统计(2026-12-17 核对):
#   · 「终末地各版本与卡池抽数统计」表(BV1Eiyiz8Evx,11-24):各版 = 特许可用 |
#     基础 | 当期,单位 = 抽 —— 1.0 = 237|154|30、1.1 = 76|16|20、1.2 = 94|23|20、
#     1.3 = 62|12|20、1.4 = 91|21|20、1.5 = 68|12|10、1.6 = 78|12|20;
#   · 逐项「一图流」(署名苹果糖制作):1.3–1.7 各一张,分项为嵌晶玉(源石已按
#     1:75 折入,1.3 除外),另有基础 / 当期凭证张数。
# 其口径原文:统计游戏内全部资源,「包括任务宝箱周常日常信用商店」;「通行证箱子按
# 完成全部任务计算,一个箱子按平均数 12.25 玉」;「信用商店按每两天买一次玉(25)」;
# 「不统计游戏外的资源(如大小月卡和森空岛签到以及视频激励等)」;「不统计抽卡获得
# 的额外资源(如 30.60 抽获得的额外抽数以及商店兑换的限定票及红票兑换的限定票)」;
# 「只统计整数,小数点后面的会有一定偏差」。
# 录入规则:数值 = 限定抽,逐项图的玉 ÷ 500、凭证照张数;主线 / 支线 / 角色任务入
# 任务组「常驻任务」,活动入「限时任务」。1.3–1.7 有逐项图,逐项录入;1.0–1.2 只有
# 统计表 —— 未分项 = 特许可用 − 信用商店(12.5 玉/天 × 版本天数回填)− 特许凭证
# (一图流 / 静态表:1.0 新手签到与任务 22 张、1.1「新手特许赠礼」10 张、1.2 起
# 为 0);1.3 的逐项图发布于版本上线日、未列源石,未分项 = 统计表 − 分项。1.5 图上
# 合计写 34229 玉,分项相加为 34219,以分项为准;1.6 含官方追加的 3000 玉邮箱奖励;
# 1.7 为版本初快照(01-06 结束后需按事后统计复核)。
# 交叉核对(口径「零氪」):一图流终末地攒抽计算器
# (ef.yituliu.cn/tools/gacha-calculator)= 261.8 / 93.6 / 110.6 / 77.4 / 108.7 /
# 74.6 / 88.8 / 67.0;B 站让你爱上学习(不计森空岛签到/信用商店)1.0–1.3 = 262.62 /
# 93.99 / 111.29 / 75.56;次元啾啾(不计信用商店)1.3 = 77.91、1.4 = 111.88。主源较
# 一图流高 0–8 抽:通行证按约 1400 玉/版计(一图流 881.75)、周常多计一周、版本末
# 追加的邮件(1.6 差 8 抽主要在此)。
SUPPLY: dict[str, VersionSupply] = {
    # ---- 仅有统计表的三个版本:信用商店按天数回填 ----
    "1.0": VersionSupply(
        days=49,  # 统计表 237|154|30
        信用商店=credit_shop(49), 特许凭证=22, 当期凭证=30,
        未分项=237 - credit_shop(49) - 22,
    ),
    "1.1": VersionSupply(
        days=36,  # 统计表 76|16|20
        信用商店=credit_shop(36), 特许凭证=10, 当期凭证=20,
        未分项=76 - credit_shop(36) - 10,
    ),
    "1.2": VersionSupply(
        days=49,  # 统计表 94|23|20
        信用商店=credit_shop(49), 当期凭证=20,
        未分项=94 - credit_shop(49),
    ),
    # ---- 逐项图(末尾为图上分项合计)----
    "1.3": VersionSupply(  # BV1SU766CEon 06-05:29929 玉(未列源石)+ 当期 20
        days=41,
        日常周常=22.8, 通行证=2.778,
        常驻任务={"支线": 0.83, "角色任务": 2.4},
        限时任务={"活动": 14.2},
        探索=4.37, 基建=1.2, 邮件=7.8, 杂项=1.43, 信用商店=1.05, 预热签到=1.0,
        当期凭证=20,
        未分项=62 - 29929 / JADE_PER_PULL,
    ),
    "1.4": VersionSupply(  # BV1xR4X68EVJ 08-30:45435 玉 + 当期 20
        days=48,
        日常周常=26.2, 通行证=2.85,
        常驻任务={"主线": 2.85, "支线": 1.75, "角色任务": 1.2},
        限时任务={"活动": 30.4},
        探索=10.76, 基建=3.33, 邮件=6.6, 杂项=2.73, 信用商店=1.2, 预热签到=1.0,
        当期凭证=20,
    ),
    "1.5": VersionSupply(  # BV1Jeac6DEDn 09-24:分项合计 34219 玉 + 当期 10
        days=43,
        日常周常=24.6, 通行证=2.778,
        常驻任务={"支线": 1.1, "角色任务": 1.2},
        限时任务={"活动": 20.0},
        探索=6.65, 基建=1.36, 邮件=7.0, 杂项=1.65, 信用商店=1.1, 预热签到=1.0,
        当期凭证=10,
    ),
    "1.6": VersionSupply(  # BV1mEJ16xESz(置顶,版本末):38886 玉 + 当期 20
        days=41,
        日常周常=22.4, 通行证=2.802,
        常驻任务={"主线": 2.4, "支线": 1.22, "角色任务": 1.2},
        限时任务={"活动": 20.4},
        探索=9.79, 基建=1.2, 邮件=12.2, 杂项=2.16, 信用商店=1.0, 预热签到=1.0,
        当期凭证=20,
    ),
    "1.7": VersionSupply(  # BV1j9ykzGEKs(置顶,版本初快照):29161 玉 + 当期 10
        days=42,  # 预估
        日常周常=23.2, 通行证=2.802,
        常驻任务={"支线": 0.85, "角色任务": 1.2},
        限时任务={"活动": 14.2},
        探索=4.99, 基建=1.57, 邮件=6.2, 杂项=1.26, 信用商店=1.05, 预热签到=1.0,
        当期凭证=10,
    ),
}


def _known_names() -> set[str]:
    """取舍名单里的合法名字 = 全部类别 + 全表出现过的「组.名称」:名单按全表校验,
    个别版本没录某项不算拼错(统计时按 0 计)。"""
    return set(VersionSupply.CATEGORIES) | {k for s in SUPPLY.values() for k in s.items()}


def count_pulls(method: Callable[[VersionSupply], float] = VersionSupply.total_pulls
                ) -> dict[str, float]:
    """逐版本汇总(未四舍五入;行序 = 版本序):对每个版本调用供给对象的统计方法,
    如 count_pulls(VersionSupply.f2p_pulls)。"""
    return {v: method(s) for v, s in SUPPLY.items()}


# ---------------------------------------------------------------- 输出
def _fmt(x: float) -> str:
    """最多两位小数,去掉尾零;零值留空(—)。"""
    return f"{x:.2f}".rstrip("0").rstrip(".") if x else "—"


def _cells(values: Sequence[float]) -> list[str]:
    """逐版本抽数 → 单元格(末尾追加合计)。"""
    return [_fmt(x) for x in values] + [_fmt(sum(values))]


def _markdown(label: str, tail: str, rows: list[tuple[str, list[str]]]) -> str:
    """rows = (行名, 逐版本单元格 + 合计);label / tail = 首列与末列的表头。"""
    cols = list(SUPPLY)
    head = "| " + " | ".join([label, *cols, tail]) + " |"
    sep = "|" + "---|" * (len(cols) + 2)
    return "\n".join([head, sep,
                      *(f"| {name} | " + " | ".join(cells) + " |" for name, cells in rows)])


def _rows(picked: dict[str, dict[str, float]]) -> list[tuple[str, list[str]]]:
    """picked = 逐版本 → {条目: 限定抽} → 表格行(任务组先给合计行,再列各项)。"""
    per_version = list(picked.values())
    names: list[str] = []
    for leaves in per_version:
        names += [k for k in leaves if k not in names]
    rows = []
    for cat in VersionSupply.CATEGORIES:
        mine = [k for k in names if k == cat or k.startswith(cat + ".")]
        if not mine:
            continue
        rows.append((cat, _cells([sum(v.get(k, 0.0) for k in mine) for v in per_version])))
        if "." in mine[0]:
            rows += [(f"└ {k.split('.', 1)[1]}", _cells([v.get(k, 0.0) for v in per_version]))
                     for k in mine]
    return rows


def _csv(text: str) -> list[str]:
    return [x.strip() for x in text.replace("，", ",").split(",") if x.strip()]


def main(caliber: str | None = None, include: str = "", exclude: str = "") -> None:
    """控制台打印供给表(类别 × 版本,单位 = 限定抽)与各预设口径的逐版本 / 累计抽数。
    给了 caliber / include / exclude 时,类别表只列口径内的条目,并加「当前取舍」行。"""
    inc, exc = _csv(include), _csv(exclude)
    try:
        if caliber is not None and caliber not in VersionSupply.CALIBERS:
            raise ValueError(f"未登记的口径:{caliber!r}")
        picked = {v: s.picked(caliber, include=inc, exclude=exc) for v, s in SUPPLY.items()}
    except ValueError as e:
        raise SystemExit(f"{e};可选类别:{'、'.join(VersionSupply.CATEGORIES)}"
                         f";预设口径:{'、'.join(VersionSupply.CALIBERS)}") from e
    days = [s.days for s in SUPPLY.values()]
    print("全勤资源供给表 · 单位 = 限定抽(玉 ÷ 500,源石 × 75 ÷ 500,"
          "凭证 1 张 = 1 抽;数据与来源见 gacha_count_pulls.py)")
    print(_markdown("类别", "合计", [
        ("版本天数", [str(d) for d in days] + [str(sum(days))]),
        *_rows(picked),
    ]))
    calibers = [(name, _cells([method(s) for s in SUPPLY.values()]))
                for name, method in VersionSupply.CALIBERS.items()]
    if caliber is not None or inc or exc:
        calibers.append(("当前取舍", _cells([sum(p.values(), 0.0) for p in picked.values()])))
    print(_markdown("口径", "累计", calibers))
