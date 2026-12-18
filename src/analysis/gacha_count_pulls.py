"""全勤资源供给表:逐版本 × 逐类别的限定抽数,统计口径 = 类别的取舍。

数据 = 官方「版本更新说明」里的活动与任务(任务组,名称与数量取自官方公告)+ 社区
版本末统计(莫要轻言旦古)的其余类别,换算成限定寻访可用的抽数,按版本存为
VersionSupply 对象(SUPPLY):类别 → 限定抽;类别值为 {名称: 限定抽} 时即任务组
(常驻任务 / 限时任务),条目名记作「组.名称」。基础寻访凭证进不了限定池,不录。
改口径不改
数据:VersionSupply 自带各类口径的统计方法(CALIBERS:零氪 / 大小月卡 / 所有 /
常驻任务 / 限时任务 ……),任意取舍用 count(include, exclude)。

入口:enddata analysis gacha_pulls [--caliber 口径] [--include 类别,…] [--exclude 类别,…]
      [--detail](列出任务组内的各项)
gacha.py 的全勤对照(VERSION_FREE_PULLS / total_pass_pulls)取自本表。
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from datetime import date as _date
from datetime import timedelta as _timedelta
from typing import ClassVar

from tools.tables import DATA_DIR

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
        "常驻任务",       # 任务组:「主线任务/探索任务/支线任务·名称」,名取官方公告
                          # (叙事活动 = 干员叙事任务链,计入支线任务)
        "限时任务",       # 任务组:官方「全新活动 / 活动及玩法更新」逐活动 + 作战演练
        "探索",           # 宝箱 / 醚质(图上「宝箱醚质」;1.0 另含地图探索、蚀像寻遗刻度)
        "基建",           # 地区建设
        "邮件",           # 更新补偿 / 答谢礼(图上「邮箱」)
        "杂项",           # boss / 淤积点首通、简易制作、情报收集等一次性内容(1.0 另有
                          # 行动手册 / 兑换码)
        "信用商店",
        "预热签到",       # 版本预热签到
        "特许凭证",       # 特许寻访凭证,1 张 = 1 抽
        "当期凭证",       # 限时当期凭证:卡池 7 日签到 5 + 集成配额交易 5 / 池
        "未分项",         # 过渡项:来源只给合计时的余额(见各版本注),最终应全部归类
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
        unknown = [n for n in (*names, *exclude) if not _known_name(n, known)]
        if unknown:
            raise ValueError(f"未登记的类别:{'、'.join(unknown)}")

        def hit(leaf: str, name: str) -> bool:
            # 整类 / 整组,或按「.」「·」接续的前缀(如 常驻任务.主线任务 → 主线各任务)
            return leaf == name or any(leaf.startswith(name + s) for s in (".", "·"))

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
# 版本天数 = 相邻官方维护日之差(均周四 12:00 前后停机,UTC+8;开放日登记在
# VERSION_START_DATES);最新版本 1.7 的 42 天为预估(2027-01-06 结束)。小版本号不单列:
# 1.5 的下半更新(09-24,「绚丽异彩」重构寻访开启)并入 1.5,卡池入 gacha.POOLS["1.5"]、
# 福利入 SUPPLY["1.5"]。
#
# 来源一(任务组的名称与数量)= 官方「版本更新说明」(2026-12-18 核对;
# endfield.hypergryph.com/news/<编号>,接口 web-news.hypergryph.com/api/bulletin/
# <编号>;当前版本另见官网首页「版本日历」):1.1 = 6003、1.2 = 9343、1.3 = 0439、
# 1.4 = 9335、1.5 = 2653、1.6 = 6094、1.7 = 5979;个别活动另有单独公告(如「长耳兽
# 之旅」同庆活动说明 = 0435);1.0 的「零号委托」版本内容说明(4796)正文是四张长图
# (无文本层,数值只有凭证张数),另有「宏福贺新春」系列活动说明(2660)。
#   · 1.0 公告 4796 写明:主线开放至「第二章 – 进程II – 无患之患」;四个叙事活动各是
#     「完成支线任务「…」」;三期限定寻访各配一个签到活动(「行火留烬」「灵动信使」
#     「异彩斑斓」,各给当期寻访凭证 ×5)和一期作战演练;给嵌晶玉的活动有卡莉的谷地
#     童话(拍照)、密境行者(解谜,02-24 起常驻)、烟光武陵(引入)、丰碑留名·旧创
#     (奖励随影拓丰碑「大地的弃子」「无机造物」系列更新),另有新手活动「唤醒签到」
#     「权限等阶奖励」、常驻玩法「蚀像寻遗」(行动刻度)与「协议通行证·唤醒」。
#   · 常驻任务逐个任务录入,条目名 =「主线任务 / 探索任务 / 支线任务·任务名」(1.1 起
#     任务名取公告「全新剧情」一节;主线各任务的源石数、其余任务的玉数取一图流)。1.0
#     的公告不列任务名单:取一图流的逐项清单,名称 / 分类 / 数额逐条对解包任务表,
#     蚀像寻遗的委托(重要 / 研发委托)记作「探索任务·委托名」,数额取解包委托表。
#     叙事活动(「红骑士」「以拳问心」「亡者之舞」「如同流星飞越边界」「雾隐冬梦
#     深林中」「归野」「蜜饼是我的祈愿」)公告写明是支线任务、页面下线后仍可完成,
#     每个 600 玉,记作「支线任务·名称」一笔。叙事活动就是干员叙事:解包数据集里每个
#     叙事活动是一条支线任务链的活动页(ActivityTable 的 CharacterGuide_*,跳转参数
#     指向链内任务),600 玉在链内一章的任务奖励里,活动奖励总览只是同一笔的展示;
#     此前「支线任务·叙事活动」与「干员叙事·干员名」两笔并记,1.1、1.3–1.7 各多计
#     1.2 抽,2026-12-18 并为一笔;1.0 的四条(「离群之狼」「燃尽记忆之灰」「爱，呐喊
#     和原型机」「信使的信」)同日按解包补列。链内其余各章(如「晨星降临」)自身无玉,
#     不单列。
#   · 限时任务取「全新活动」「活动及玩法更新」里产出嵌晶玉的活动,逐个活动按官方
#     名称录入;「战争回响」按赛季合计;「作战演练」干员试用活动 100 玉 / 池。
#   · 数量:1.4–1.7 公告写明各活动的嵌晶玉,直接采用;1.0–1.3 公告多只写「累计可
#     获得【嵌晶玉】…等奖励」,取一图流终末地攒抽计算器的逐项数
#     (ef.yituliu.cn/tools/gacha-calculator,数据块含逐项明细)。版本内签到活动给
#     当期凭证(计入「当期凭证」),版本前的预热签到 500 玉单列「预热签到」。
#   · 一图流的名称与官方不一致处按官方改正(兽吼 → 兽犼、刻宇铭星 → 镌宇铭星·留影、
#     愤声 → 忿声、影拓丰碑·灼痛疤痕 → 丰碑留名·炽痕、长耳兔之旅 → 长耳兽之旅;1.0 的
#     再次启程 / 临战修整 / 四方会谈 / 基地前站 / 晚安大树 → 再度启程 / 临战休整 /
#     四方会议 / 基建前站 / 晚安，大树;影拓丰碑的两个系列 → 丰碑留名·旧创一笔)。
# 来源二(其余类别)= B 站「莫要轻言旦古」的版本末统计(2026-12-17 核对):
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
# 核对:1.4–1.7 莫氏「活动」= 官方限时活动之和(不含作战演练);莫氏「角色任务」=
# 叙事活动(干员叙事任务链,600 玉 / 条),与官方名称一一对应。作战演练 100 玉 / 池两家
# 逐项图都未单列,按官方公告与解包数据计入,故 1.3–1.7 的合计较莫氏高 0.2–0.4 抽。
# 录入规则:合计始终由各类相加得出,不接受「给定合计再回推余额」的写法。1.0–1.2 莫氏
# 只有统计表 —— 任务组取官方 / 一图流的逐项数,信用商店按 12.5 玉/天 × 版本天数回填,
# 特许凭证取一图流 / 静态表(1.0 唤醒签到 12 张 + 公测启程答谢礼 10 张、1.1「新手特许
# 赠礼」10 张、1.2 起为 0);统计表「特许可用」减去其余各类的余额暂记「未分项」(显式
# 数值,注释写明来源),最终应全部归类。1.0 的其余类别已按一图流逐项拆到探索 / 基建 /
# 邮件 / 杂项(「地区探索与建设」= 莫氏的探索 + 基建;行动手册 / 简制手册 / 兑换码归
# 杂项),余额是日常周常、通行证与四号谷地的地区探索与建设(一图流 1.0 只列了武陵);
# 1.1、1.2 的余额同样暂记,待拆清。1.3–1.7 其余类别逐项取自莫氏;1.3 的逐项图发布于
# 版本上线日、未列源石,差额同样暂记「未分项」。
# 1.5 图上合计写 34229 玉,分项相加为 34219,以分项为准;1.6 含官方追加的 3000 玉
# 邮箱奖励;1.7 为版本初快照(01-06 结束后需按事后统计复核)。
# 交叉核对(口径「零氪」,各家均未计作战演练):一图流终末地攒抽计算器 =
# 261.8 / 93.6 / 110.6 / 77.4 / 108.7 / 74.6 / 88.8 / 67.0;B 站让你爱上学习(不计
# 森空岛签到/信用商店)1.0–1.3 = 262.62 / 93.99 / 111.29 / 75.56;次元啾啾(不计信用
# 商店)1.3 = 77.91、1.4 = 111.88。莫氏较一图流高 0–8 抽:通行证按约 1400 玉/版计
# (一图流 881.75)、周常多计一周、版本末追加的邮件(1.6 差 8 抽主要在此)。
# 与解包数据对拍(enddata analysis gacha_pulls --check,数据 = enddata collection tasks
# 产出的 data/tasks):表里的任务(主线按奖励里的源石折算)与活动逐条对解包,已实锤的
# 数额各数据源一致(300 余项吻合);解包数据集给不出的(刮刮乐、网页活动、密境行者、
# 战争回响按版本拆分)与快照里已被移除的旧活动(1.0 的「宏运连连乐」等)不是 0,表里
# 的手工值照常计入 —— 数据源是 --depth 1 快照,产物侧累计保留。一图流与解包数额不同
# 的以解包为准(1.0「职责所在」「封装扩容5」「余波暂平」,差额留在未分项)。
SUPPLY: dict[str, VersionSupply] = {
    "1.0": VersionSupply(  # 「零号委托」(公告 4796,正文为四张长图;春节活动另见 2660)
        days=49,
        # 1.0–1.2 莫氏只有统计表:其余类别按一图流逐项明细拆(2026-12-18),
        # 拆不开的见「未分项」
        探索={  # 一图流「地区探索与建设」的地图部分 + 蚀像寻遗的刻度 / 储藏箱(仅武陵,
            "武陵城地图": 16.06, "景玉谷地图": 4.31, "武陵·醚质阶段1-8": 2.55,  # 四号谷地未列
            "蚀像寻遗刻度": 4.0, "蚀像寻遗储藏箱": 3.18},
        基建={  # 一图流「地区探索与建设」的建设部分
            "武陵·地区建设等级2-6": 2.0, "武陵·据点防御·天王坪援建点1-2级": 0.32},
        邮件={"更新补偿": 2.2, "玩家调研问卷": 2.7},
        杂项={  # 开服一次性内容:行动手册(节点奖励 12 × 750 玉 / 集成工业模拟 / 训练教学 / 首通)
            "行动手册·节点奖励": 18.0, "行动手册·集成工业模拟": 2.62,
            "行动手册·训练/教学": 1.2, "行动手册·首通": 1.75, "简制手册": 7.55,
            "兑换码": 4.3, "武陵·模拟空间·零号委托": 0.72},
        信用商店=credit_shop(49),
        特许凭证=22,  # 唤醒签到 14 日签到 12 张(解包)+ 公测启程答谢礼 10 张(一图流)
        当期凭证=30,  # 三期限定池各 10:池期签到 5(公告 ×5,解包 1+2+2)+ 集成配额交易 5
        常驻任务={  # 逐个任务录入(2026-12-18):分类 / 名称 / 数额取解包任务表,--check 全部一致;
            # 一图流 1.0 的写法与解包不同处按解包改正(再度启程 / 临战休整 / 四方会议 /
            # 基建前站 / 晚安，大树);数额不同的 3 条(「职责所在」「封装扩容5」
            # 「余波暂平」)以解包为准;「寻找莫莉」「重建指挥部·其一」「能量清淤」
            # 一图流漏列,按同组任务补列
            "主线任务·基地解围": 0.45, "主线任务·谷地重启": 0.3,
            "主线任务·重整旗鼓": 0.6, "主线任务·西行入谷": 0.3,
            "主线任务·庇护之所": 0.3, "主线任务·建立据点": 0.45,
            "主线任务·踏破雾火": 0.45, "主线任务·要塞决战": 0.15,
            "主线任务·开拓前路": 0.45, "主线任务·准备工作": 0.15,
            "主线任务·修缮进展": 0.15, "主线任务·再度启程": 0.15,
            "主线任务·穿越研究园": 0.3, "主线任务·推开园门": 0.3,
            "主线任务·园区穿行": 0.3, "主线任务·诡楼寻踪": 0.6,
            "主线任务·山道下行": 0.15, "主线任务·矿脉断章": 0.3,
            "主线任务·踏足矿脉": 0.3, "主线任务·世代摇篮": 0.3,
            "主线任务·临战休整": 0.15, "主线任务·初入终局": 0.15,
            "主线任务·酝酿反击": 0.3, "主线任务·烙铁灼痕": 0.3,
            "主线任务·前线奔袭": 0.15, "主线任务·未熄火种": 0.3,
            "主线任务·神秘信号": 0.45, "主线任务·四方会议": 0.15,
            "主线任务·初探武陵": 0.15, "主线任务·误入清波寨": 0.3,
            "主线任务·前往武陵城": 0.3, "主线任务·惊鸿一瞥": 0.15,
            "主线任务·东风就绪": 0.3, "主线任务·穆如清风": 0.3,
            "主线任务·潮涌汹汹": 0.15, "主线任务·无患之患": 0.3,
            "探索任务·重启地区物资调度·其一": 0.1,
            "探索任务·重启地区物资调度·其二": 0.1,
            "探索任务·据点建设·难民暂居处·其一": 0.1,
            "探索任务·据点建设·难民暂居处·其二": 0.1,
            "探索任务·据点建设·难民暂居处·其三": 0.1,
            "探索任务·据点防御建设": 0.15, "探索任务·帝江号升级维护·一": 0.05,
            "探索任务·帝江号升级维护·二": 0.05,
            "探索任务·据点部署·重建指挥部": 0.1,
            "探索任务·据点建设·重建指挥部·其一": 0.1,
            "探索任务·据点建设·重建指挥部·其二": 0.1,
            "探索任务·据点建设·重建指挥部·其三": 0.1,
            "探索任务·据点部署·基建前站": 0.1,
            "探索任务·据点建设·基建前站·其一": 0.1,
            "探索任务·据点建设·基建前站·其二": 0.1,
            "探索任务·据点建设·基建前站·其三": 0.1,
            "探索任务·据点建设·天王坪援建点·一": 0.05, "探索任务·稼穑不易": 0.08,
            "探索任务·科学兴农": 0.03, "探索任务·装备精锻": 0.05,
            "探索任务·回收装备模板箱": 0.05, "探索任务·仓储节点·其一": 0.05,
            "探索任务·仓储节点·其二": 0.05, "探索任务·集成管家": 0.1,
            "探索任务·职责所在": 0.15, "探索任务·照常升起": 0.1,
            "探索任务·古董无人机": 0.1, "探索任务·高空救援": 0.1,
            "探索任务·风雨欲来·枢纽区": 0.05,
            "探索任务·风雨欲来·阿伯莉采石场": 0.05,
            "探索任务·风雨欲来·矿脉源区": 0.05, "探索任务·风雨欲来·供能高地": 0.05,
            "探索任务·风雨欲来·终": 0.05, "探索任务·机械救星": 0.05,
            "探索任务·爆破救援": 0.1, "探索任务·消失的爱人": 0.05,
            "探索任务·漏网之虫": 0.1, "探索任务·幻觉": 0.15,
            "探索任务·维修总动员": 0.15, "探索任务·尘封旧档": 0.15,
            "探索任务·三脚架之家": 0.06, "探索任务·安“桩”不易": 0.08,
            "探索任务·检修无小事": 0.1, "探索任务·水中诡事": 0.1,
            "探索任务·出师三剑": 0.1, "探索任务·钟鸣三到": 0.1,
            "探索任务·池中宝": 0.1, "探索任务·能量清淤": 0.05,
            "探索任务·生产工业爆炸物": 0.05, "探索任务·虫不语·开篇": 0.12,
            "探索任务·虫不语·摘菱屿": 0.12, "探索任务·虫不语·南山": 0.12,
            "探索任务·虫不语·尾声": 0.15, "探索任务·追逐的脚步": 0.2,
            "支线任务·无色印记·发现": 0.15, "支线任务·无色印记·探寻": 0.15,
            "支线任务·无色印记·揭示": 0.15, "支线任务·商路难走": 0.15,
            "支线任务·生意难做": 0.15, "支线任务·好人难寻": 0.15,
            "支线任务·再访基地": 0.15, "支线任务·再访基地·终": 0.15,
            "支线任务·使命虽小": 0.12, "支线任务·重振士气": 0.12,
            "支线任务·流言蜚语": 0.12, "支线任务·希望与代价·其一": 0.15,
            "支线任务·希望与代价·其二": 0.15, "支线任务·帮人帮到底": 0.2,
            "支线任务·驰援采石场": 0.3, "支线任务·修复大型起重机": 0.3,
            "支线任务·深层管理区救援": 0.3, "支线任务·环带来客·其一": 0.15,
            "支线任务·环带来客·其二": 0.15, "支线任务·紧急救助": 0.15,
            "支线任务·寻找莫莉": 0.15, "支线任务·晚安，大树·其一": 0.15,
            "支线任务·晚安，大树·其二": 0.15, "支线任务·内部敌人": 0.2,
            "支线任务·机器人之梦": 0.2, "支线任务·驮兽与我": 0.3,
            # 蚀像寻遗(常驻玩法):引导任务 100 玉 + 版本委托 300 玉(一图流记作
            # 「蚀像寻遗·零号委托」;解包里三个版本的同名任务各 300 玉,分不清版本,
            # 1.0–1.2 各记一笔)+ 重要委托 Ⅰ–Ⅲ + 研发委托,委托的奖励在委托表里
            "探索任务·蚀像寻遗": 0.8, "探索任务·像差探索计划Ⅰ": 0.3,
            "探索任务·像差探索计划Ⅱ": 0.3, "探索任务·像差探索计划Ⅲ": 0.3,
            "探索任务·作战研发·战术节奏": 0.12,
            "探索任务·作战研发·碎片化医疗": 0.12,
            "探索任务·作战研发·装甲镀层": 0.12,
            "探索任务·探索研发·协议稳定2": 0.06,
            "探索任务·探索研发·协议稳定3": 0.12,
            "探索任务·探索研发·协议稳定4": 0.06,
            "探索任务·探索研发·协议稳定5": 0.12,
            "探索任务·探索研发·协议稳定6": 0.06,
            "探索任务·探索研发·封装扩容2": 0.06,
            "探索任务·探索研发·封装扩容3": 0.12,
            "探索任务·探索研发·封装扩容4": 0.06,
            "探索任务·探索研发·封装扩容5": 0.06,
            "探索任务·探索研发·紊乱耐受1": 0.12,
            "探索任务·探索研发·爆炸物携行2": 0.12,
            "探索任务·转化研发·结核精炼1": 0.2,
            # 叙事活动 = 干员叙事任务链(公告 4796:完成支线任务「…」),600 玉在一章
            "支线任务·离群之狼": 1.2, "支线任务·燃尽记忆之灰": 1.2,
            "支线任务·爱，呐喊和原型机": 1.2, "支线任务·信使的信": 1.2,
        },
        限时任务={
            "宏运连连乐": 9.64, "卡莉的谷地童话": 3.0, "烟光武陵": 2.4,
            "丰碑留名·旧创": 4.8, "密境行者·密境初显": 3.6, "暖笺贺春": 0.72,
            "作战演练": 0.6,  # 莱万汀 / 洁尔佩塔 / 伊冯三池各 100 玉
        },  # 「丰碑留名·旧创」是给奖励的限时活动(解包 16 阶段 × 150 玉),奖励随「影拓丰碑」
           # 「大地的弃子」「无机造物」两个系列更新(一图流按系列分列两条,各 2.4 抽);
           # 「密境行者·密境初显」= 活动·空间组;「宏运连连乐」快照已移除;
           # 「暖笺贺春」是网页活动
        # 统计表「特许可用」237 减其余各类的余额:日常周常(49 天 ≈ 26.6 抽)、通行证、
        # 四号谷地的地区探索与建设(一图流 1.0 只列了武陵),外加一图流与解包对不上的零头
        未分项=87.715,
    ),
    "1.1": VersionSupply(  # 「新潮起,故渊离」;活动数量取一图流
        days=36,
        信用商店=credit_shop(36), 特许凭证=10, 当期凭证=20,
        常驻任务={
            "主线任务·共饮一江水": 0.15, "主线任务·分道扬镳": 0.45,
            "主线任务·又是一波起": 0.3, "主线任务·意外来袭": 0.3,
            "主线任务·旧泉涸处新潮生": 0.3, "主线任务·水清顽石现": 0.3,
            "主线任务·深入迷局": 0.3, "主线任务·逐波向水中": 0.3,
            "主线任务·风平水不静": 0.3,
            "探索任务·据点建设·天王坪援建点·二": 0.1, "探索任务·侵蚀中的呼救": 0.15,
            "支线任务·夺宝奇兵·其一": 0.15, "支线任务·夺宝奇兵·其二": 0.1,
            "支线任务·夺宝奇兵·其三": 0.15, "支线任务·泉中客·其一": 0.1,
            "支线任务·泉中客·其二": 0.2, "支线任务·泉中客·其三": 0.05,
            "支线任务·红骑士": 1.2,  # 叙事活动 = 干员叙事任务链,600 玉在链内一章
            # 蚀像寻遗:版本委托 300 玉 + 重要委托 Ⅳ + 研发委托(数额取解包委托表)
            "探索任务·蚀像寻遗": 0.6, "探索任务·像差探索计划Ⅳ": 0.3,
            "探索任务·作战研发·蓄能爆发": 0.12, "探索任务·探索研发·协议稳定7": 0.06,
            "探索任务·探索研发·协议稳定8": 0.12, "探索任务·探索研发·封装扩容6": 0.06,
        },
        限时任务={
            "净流涤尘": 3.2, "生存特训": 3.2, "泉流无声": 2.4, "物资供给·开拓节": 2.4,
            "丰碑留名·炽痕": 2.4, "密境行者·行探险窟": 2.4,
            "长耳兽之旅": 0.6,  # 愚人节同庆活动(单独公告 0435),独立于密境行者
            "作战演练": 0.4,
        },
        未分项=41.94,  # 统计表「特许可用」76 减其余各类的余额,暂记,待拆清
    ),
    "1.2": VersionSupply(  # 「春晓时」;活动数量取一图流,焕新月卡赠礼为公告数
        days=49,
        信用商店=credit_shop(49), 当期凭证=20,
        常驻任务={
            "主线任务·墙崩因隙": 0.3, "主线任务·大器晚成": 0.3,
            "主线任务·当时携手处": 0.3, "主线任务·志同道合": 0.45,
            "主线任务·水火不容": 0.45, "主线任务·浪白风初起": 0.15,
            "主线任务·破阵": 0.15, "主线任务·自由意志": 0.6, "主线任务·致命邀约": 0.3,
            "主线任务·阵外潮起声犹震": 0.3,
            "探索任务·据点建设·心脏修缮站·一": 0.1,
            "探索任务·据点建设·心脏修缮站·二": 0.1, "探索任务·净水节点": 0.1,
            "探索任务·粉丝见面会": 0.1, "探索任务·致后来人": 0.15,
            "探索任务·分忧解难": 0.1,
            "支线任务·同袍·无名": 0.2, "支线任务·同袍·追忆": 0.15,
            "支线任务·同袍·纪念": 0.05, "支线任务·同袍·明天": 0.05,
            "支线任务·重逢故人·其一": 0.15, "支线任务·重逢故人·其二": 0.15,
            "支线任务·老人与潮·其一": 0.35, "支线任务·老人与潮·其二": 0.1,
            "支线任务·街角的商店·其一": 0.2, "支线任务·街角的商店·其二": 0.15,
            "支线任务·街角的商店·其三": 0.12, "支线任务·再引春来·其一": 0.18,
            "支线任务·再引春来·其二": 0.05, "支线任务·再引春来·其三": 0.05,
            # 蚀像寻遗:版本委托 300 玉 + 重要委托 Ⅴ Ⅵ + 研发委托(数额取解包委托表)
            "探索任务·蚀像寻遗": 0.6, "探索任务·像差探索计划Ⅴ": 0.3,
            "探索任务·像差探索计划Ⅵ": 0.3, "探索任务·探索研发·协议稳定9": 0.12,
            "探索任务·探索研发·协议稳定10": 0.06, "探索任务·探索研发·封装扩容7": 0.06,
            "探索任务·探索研发·封装扩容8": 0.12, "探索任务·探索研发·紊乱耐受2": 0.12,
            "探索任务·作战研发·应力回馈": 0.12, "探索任务·作战研发·能量捕获": 0.12,
            "探索任务·转化研发·结核精炼2": 0.2,
        },
        限时任务={
            "焕新月卡赠礼": 12.0,
            # 奖励经物资兑换处发放,解包的阶段表里没有奖励配置
            "集成援助·掌中救星": 3.2,
            # 一图流合计 2.8 抽:拍照任务 900 玉 + 联动签到 500 玉,按解包拆成两项
            "镌宇铭星·留影": 1.8, "镌宇铭星签到": 1.0,
            "镇绥蚀海": 2.4, "物资供给·武陵特厨": 2.4, "息壤妙用": 2.4,
            "丰碑留名·秽流": 2.4, "作战演练": 0.2,
        },
        未分项=56.955,  # 统计表「特许可用」94 减其余各类的余额,暂记,待拆清
    ),
    "1.3": VersionSupply(  # 「寻遗散记」(BV1SU766CEon 逐项图;活动数量取一图流)
        days=41,
        日常周常=22.8, 通行证=2.778, 探索=4.37, 基建=1.2, 邮件=7.8, 杂项=1.43,
        信用商店=1.05, 预热签到=1.0,
        常驻任务={
            "探索任务·据点建设·天王坪援建点·三": 0.1, "探索任务·古崖论剑": 0.15,
            "探索任务·选剑演武": 0.15,
            "支线任务·藏剑于谷": 0.48, "支线任务·藏剑于谷·小兽的赠礼": 0.12,
            "支线任务·以拳问心": 1.2, "支线任务·亡者之舞": 1.2,  # 叙事活动
        },
        限时任务={
            "危机合约 重燃测试作战": 4.0, "卡莉的武陵童话": 3.0, "寻剑幽谷": 2.4,
            "演武集算": 2.4, "丰碑留名·忿声": 2.4, "作战演练": 0.4,
        },
        当期凭证=20,
        未分项=2.142,  # 逐项图未列源石:统计表 62 减分项 59.858 的余额,暂记,待拆清
    ),
    "1.4": VersionSupply(  # 「向渊行」(公告 9335;BV1xR4X68EVJ 逐项图)
        days=48,
        日常周常=26.2, 通行证=2.85, 探索=10.76, 基建=3.33, 邮件=6.6, 杂项=2.73,
        信用商店=1.2, 预热签到=1.0,
        常驻任务={  # 「晨星降临」是叙事活动「如同流星飞越边界」任务链的首章,自身无玉
            "主线任务·归途之始": 0.3, "主线任务·拨云见日": 0.3, "主线任务·物非人是": 0.3,
            "主线任务·谈剑问迹": 0.3, "主线任务·“归途”": 0.3, "主线任务·异乡归人": 0.3,
            "主线任务·余晖未却": 0.3, "主线任务·长风破浪": 0.75,
            "探索任务·据点建设·心脏修缮站·三": 0.1,
            "探索任务·据点部署·盈天台建设站": 0.1,
            "探索任务·据点建设·盈天台建设站·一": 0.1,
            "探索任务·据点建设·盈天台建设站·二": 0.1, "探索任务·填隙柱地": 0.45,
            "探索任务·观蚀影记": 0.1, "探索任务·往日珍瑰": 0.1,
            "支线任务·如同流星飞越边界": 1.2,  # 叙事活动,600 玉在链内末章「曳空流星」
            "支线任务·月往日来": 0.2, "支线任务·悲伤总无声": 0.1,
            "支线任务·刀剑无名·一": 0.1, "支线任务·刀剑无名·二": 0.1,
            "支线任务·刀剑无名·三": 0.1, "支线任务·有家难奔": 0.1,
        },
        限时任务={
            "宏运连连乐": 10.0, "相伴赠礼": 6.0, "根脉奇境": 3.2, "北观禁土": 2.4,
            "炽燃！竞技大会！": 2.4, "丰碑留名·兽犼": 2.4, "密境行者·六方巧境": 2.4,
            "战争回响": 1.6, "作战演练": 0.4,
        },
        当期凭证=20,
    ),
    "1.5": VersionSupply(  # 「雪凇幽梦」(公告 2653;BV1Jeac6DEDn 逐项图)
        days=43,
        日常周常=24.6, 通行证=2.778, 探索=6.65, 基建=1.36, 邮件=7.0, 杂项=1.65,
        信用商店=1.1, 预热签到=1.0,
        常驻任务={
            "探索任务·据点建设·盈天台建设站·其三": 0.1, "探索任务·悬崖下的靶场": 0.15,
            "探索任务·钟鸣人归": 0.3,
            "支线任务·雾隐冬梦深林中": 1.2,  # 叙事活动
            "支线任务·终其一生": 0.4, "支线任务·命运的明示": 0.15,
        },
        限时任务={
            "集成援助·泡泡出击": 3.2, "陵水渡秋": 3.0, "雪降深林": 2.4,
            "挽弓试炼": 2.4, "于钟鸣的旧城": 2.4, "跑者运动会": 2.4,
            "丰碑留名·刻影": 2.4, "战争回响": 1.2, "融合！山团团！": 0.6,
            "作战演练": 0.2,
        },
        当期凭证=10,
    ),
    "1.6": VersionSupply(  # 「丹青渡」(公告 6094;BV1mEJ16xESz 置顶逐项图,版本末)
        days=41,
        日常周常=22.4, 通行证=2.802, 探索=9.79, 基建=1.2, 邮件=12.2, 杂项=2.16,
        信用商店=1.0, 预热签到=1.0,
        常驻任务={
            "主线任务·入丹青": 0.45, "主线任务·洞我执": 0.6, "主线任务·着新墨": 0.45,
            "主线任务·知兴衰": 0.45, "主线任务·见纵横": 0.45,
            "探索任务·奇闻满地跑": 0.15, "探索任务·后目的地": 0.15,
            "探索任务·开画大吉": 0.1, "探索任务·农植自动化改造": 0.04,
            "支线任务·归野": 1.2,  # 叙事活动
            "支线任务·无终之恋": 0.25, "支线任务·前缘再续": 0.15,
            "支线任务·纪念日": 0.2, "支线任务·缘缘庄经营·其一": 0.06,
            "支线任务·缘缘庄经营·其二": 0.06, "支线任务·缘缘庄经营·其三": 0.06,
        },
        限时任务={
            "危机合约 浸蓝测试作战": 4.0, "卡莉的芳菲童话": 3.0, "墨分诸彩": 2.4,
            "百趣演武": 2.4, "丰碑留名·魇林": 2.4, "密境行者·画外遗光": 2.4,
            "烟火生缘": 2.0, "战争回响": 1.2, "予众魂的新光影": 0.6, "作战演练": 0.4,
        },
        当期凭证=20,
    ),
    "1.7": VersionSupply(  # 「穿越甚大蘑境与你相逢」(公告 5979;BV1j9ykzGEKs 置顶图,
        days=42,  # 版本初快照)
        日常周常=23.2, 通行证=2.802, 探索=4.99, 基建=1.57, 邮件=6.2, 杂项=1.26,
        信用商店=1.05, 预热签到=1.0,
        常驻任务={
            "探索任务·走近巨菇": 0.15,
            "支线任务·蜜饼是我的祈愿": 1.2,  # 叙事活动
            "支线任务·醉后派对": 0.4, "支线任务·重建家园·其一": 0.1,
            "支线任务·重建家园·其二": 0.1, "支线任务·重建家园·其三": 0.1,
        },
        限时任务={
            "蘑菇！蕈类！真菌！": 2.4, "方兴！竞技大会！": 2.4, "丰碑揭示·暴虐": 2.4,
            "阵列建设：旧伤弥合": 2.0, "“幸运萝卜”的妙趣游乐": 2.0, "战争回响": 1.2,
            "密境行者·菌类秘事": 1.2, "分拣吧！管礼员": 0.6, "作战演练": 0.2,
        },
        当期凭证=10,
    ),
}


def _known_names() -> set[str]:
    """取舍名单里的合法名字 = 全部类别 + 全表出现过的「组.名称」:名单按全表校验,
    个别版本没录某项不算拼错(统计时按 0 计)。"""
    return set(VersionSupply.CATEGORIES) | {k for s in SUPPLY.values() for k in s.items()}


def _known_name(name: str, known: set[str]) -> bool:
    """名单里的一个名字是否可用:本身是类别或条目,或是若干条目的共同前缀(按
    「.」「·」接续,如 常驻任务.主线任务)。"""
    return name in known or any(
        k.startswith(name + sep) for k in known for sep in (".", "·"))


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


def _rows(picked: dict[str, dict[str, float]], detail: bool = False
          ) -> list[tuple[str, list[str]]]:
    """picked = 逐版本 → {条目: 限定抽} → 表格行;任务组先给合计行,detail=True 时再
    列组内各项(按录入顺序;同一条目跨版本排在一起)。同一类别可以有的版本录成组、
    有的版本只录合计(1.0 的邮件是组,1.3–1.7 是数值):明细只列带「.」的条目。"""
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
        rows += [(f"└ {k.split('.', 1)[1]}", _cells([v.get(k, 0.0) for v in per_version]))
                 for k in mine if detail and "." in k]
    return rows


def _csv(text: str) -> list[str]:
    return [x.strip() for x in text.replace("，", ",").split(",") if x.strip()]


# ------------------------------------------------- 与解包数据集(data/tasks)对拍
TASKS_DIR = DATA_DIR / "tasks"
STONE_ITEM = "item_originium_recharge"  # 衍质源石:任务奖励里的源石,按 1:75 折玉

# 各版本开放日(官方维护日,UTC+8;见上方供给表说明):把数据集里活动的开始时间归到版本
VERSION_START_DATES: dict[str, str] = {
    "1.0": "2026-01-22", "1.1": "2026-03-12", "1.2": "2026-04-17", "1.3": "2026-06-05",
    "1.4": "2026-07-16", "1.5": "2026-09-02", "1.6": "2026-10-15", "1.7": "2026-11-25",
}

# 账号类 / 循环类活动面板:奖励不随版本走,已由莫氏统计的日常周常 / 邮件 / 杂项等类别
# 覆盖,不算「数据集有、表的限时任务没列」
NOT_VERSION_TASK_PANELS = frozenset({
    "ActivityMore", "ActivityBenefits", "ActivityGachaBeginner", "ActivityLevelRewards",
    "ActivityMissionReward", "ActivityRewardRegistration", "ActivityReflowFormal",
    "ActivityWEBReflow", "ActivityDevelopReturn", "ActivityWeeklyTask",
    "ActivityStaminaDiscount", "ActivitySkipChapter1",
})

# 与解包数据不一致、但已查明原因的条目 → 原因:对拍标「已说明」,不计入不一致
CHECK_ACCEPTED: dict[str, str] = {
    "限时任务.焕新月卡赠礼": "公告写明最多 6000 玉(30 天);表内 32 个阶段日含活动期内领不到的天",
}

_NUMERAL = re.compile(r"·其([一二三四五六七八九十]+)$")


def load_tasks() -> dict[str, list[dict]] | None:
    """读解包任务 / 活动数据集 → {"missions": […], "activities": […]};未构建返回 None。"""
    out: dict[str, list[dict]] = {}
    for name in ("missions", "activities"):
        folder = TASKS_DIR / name
        if not folder.is_dir():
            return None
        rows = []
        for f in sorted(folder.glob("*.json")):
            try:
                rows.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):  # noqa: PERF203 - 坏条目跳过
                continue
        out[name] = rows
    return out


def version_windows() -> dict[str, tuple[_date, _date]]:
    """各版本的起止日 [开放日, 下一版开放日);最新版本的结束日 = 开放日 + 表内天数。"""
    starts = [_date.fromisoformat(d) for d in VERSION_START_DATES.values()]
    return {v: (starts[i], starts[i + 1] if i + 1 < len(starts)
                else starts[i] + _timedelta(days=SUPPLY[v].days))
            for i, v in enumerate(VERSION_START_DATES)}


def version_of(start: str | None) -> str | None:
    """一个开始时间(ISO,UTC+8)落在哪个版本窗口;开服前按 1.0,窗口外返回 None。"""
    day = _date.fromisoformat((start or "")[:10])
    if day < _date.fromisoformat(VERSION_START_DATES["1.0"]):
        return "1.0"
    return next((v for v, (lo, hi) in version_windows().items() if lo <= day < hi), None)


def _source_pulls(entry: dict) -> float | None:
    """数据集条目的限定抽:嵌晶玉 ÷ 500 + 衍质源石 × 75 ÷ 500(主线任务的奖励)+ 特许 /
    当期 / 十连特许凭证(基础、启程凭证进不了限定池,不计);条目没有可确认的合计时
    返回 None。"""
    if entry.get("gems") is None:
        return None
    tickets = entry.get("tickets") or {}
    special = (tickets.get("special", 0) + tickets.get("limited", 0)
               + 10 * tickets.get("ten", 0))
    stones = sum(r.get("count", 0) for r in entry.get("rewards") or []
                 if r.get("id") == STONE_ITEM)
    return (entry["gems"] + JADE_PER_STONE * stones + JADE_PER_PULL * special) / JADE_PER_PULL


def _named(name: str) -> str:
    """任务名的写法归一:官方说明写「刀剑无名·一」,游戏内是「刀剑无名·其一」。"""
    return _NUMERAL.sub(r"·\1", name)


def _overlaps(entry: dict, lo: _date, hi: _date) -> bool:
    """活动的开放期是否与版本窗口 [lo, hi) 有交集(长期活动 end 为空)。"""
    time = entry.get("time") or {}
    if not time.get("start"):
        return False
    start = _date.fromisoformat(time["start"][:10])
    return start < hi and (time.get("end") is None
                           or _date.fromisoformat(time["end"][:10]) >= lo)


def check_rows(data: dict[str, list[dict]]) -> list[dict]:
    """供给表的任务组 / 限时任务逐条对照解包数据集。

    每行 {version, leaf, table, source, status, note};source = 解包数据集给的限定抽
    (None = 给不出)。status:一致 / 不一致 / 无数据(数据集有该条目但没有可确认的奖励:
    网页活动、服务器下发、只有一部分)/ 源未含(快照里没有,多为已被移除的旧活动或
    表里的名称数据集对不上)/ 已说明(不一致,但 CHECK_ACCEPTED 登记了原因)。数据集给
    不出的条目不是 0,表里的手工值照常计入。同名任务在几个版本各记一笔、解包里又分不
    清版本的(蚀像寻遗的版本委托),并成一行按各版之和核对。
    """
    missions: dict[str, list[dict]] = {}
    for m in data["missions"]:
        if m.get("name"):
            missions.setdefault(_named(m["name"]), []).append(m)
    activities: dict[str, list[dict]] = {}
    for a in sorted(data["activities"], key=lambda a: (a.get("time") or {}).get("start") or ""):
        activities.setdefault(a.get("name") or "", []).append(a)
    # 任务名 → 记了它的各版本 [(版本, 限定抽)]
    listed: dict[str, list[tuple[str, float]]] = {}
    for version, supply in SUPPLY.items():
        tasks = supply.categories.get("常驻任务")
        if isinstance(tasks, dict):
            for leaf, pulls in tasks.items():
                listed.setdefault(_named(leaf.partition("·")[2]), []).append((version, pulls))

    def row(version: str, leaf: str, table: float, source: float | None,
            status: str, note: str = "") -> dict:
        return {"version": version, "leaf": leaf, "table": table, "source": source,
                "status": status, "note": note}

    def compare(version: str, leaf: str, table: float, source: float | None) -> dict:
        if source is None:
            return row(version, leaf, table, None, "无数据", "解包数据集没有可确认的奖励")
        if abs(source - table) < 0.005:  # 半换算误差内(2.5 玉)
            return row(version, leaf, table, source, "一致")
        reason = CHECK_ACCEPTED.get(leaf)
        return row(version, leaf, table, source, "已说明" if reason else "不一致",
                   reason or "以解包数据为准复核手工值")

    def named(name: str) -> list[dict]:
        """按表里的活动名取数据集条目:官方名称不带「签到」两字时补上再找(陵水渡秋)。"""
        return activities.get(name) or activities.get(name + "签到") or []

    rows = []
    for version, supply in SUPPLY.items():
        tasks = supply.categories.get("常驻任务")
        if isinstance(tasks, dict):
            for leaf, pulls in tasks.items():
                _, _, name = leaf.partition("·")
                hits, vers = missions.get(_named(name)), listed[_named(name)]
                if hits and len(hits) > 1 and len(vers) > 1:
                    # 解包里的同名任务分不清属于哪一版:记在首个版本,按各版之和对合计
                    if vers[0][0] != version:
                        continue
                    table = sum(p for _, p in vers)
                    source = sum(_source_pulls(m) or 0.0 for m in hits)
                    rows.append(row("+".join(v for v, _ in vers), f"常驻任务.{leaf}", table,
                                    source, "一致" if abs(source - table) < 0.005 else "不一致",
                                    f"解包里 {len(hits)} 个同名任务分不清版本,按各版之和核对"))
                    continue
                if hits:  # 任务(含主线:按奖励里的源石折算)
                    rows.append(compare(version, f"常驻任务.{leaf}", pulls,
                                        sum(_source_pulls(m) or 0.0 for m in hits)))
                    continue
                # 叙事活动 = 干员叙事任务链的活动页:按活动名对
                acts = [a for a in named(name) if _source_pulls(a) is not None]
                if acts:
                    rows.append(compare(version, f"常驻任务.{leaf}", pulls,
                                        _source_pulls(acts[0])))
                else:
                    rows.append(row(version, f"常驻任务.{leaf}", pulls, None, "源未含",
                                    "解包数据集里没有同名任务 / 活动"))
        limited = supply.categories.get("限时任务")
        if not isinstance(limited, dict):
            continue
        for name, pulls in limited.items():
            leaf = f"限时任务.{name}"
            acts = named(name)
            if not acts and "·" in name:
                # 「密境行者·六方巧境」这类:表名 = 活动·空间组,数据集挂在活动条目下
                prefix, _, group = name.partition("·")
                parent = next((a for a in activities.get(prefix, []) if any(
                    g.get("name") == group for g in a.get("spaceGroups") or [])), None)
                if parent:
                    rows.append(row(version, leaf, pulls, None, "无数据", parent["rewardNote"]))
                    continue
            mine = [a for a in acts if version_of((a.get("time") or {}).get("start")) == version]
            known = [p for a in mine if (p := _source_pulls(a)) is not None]
            if known:
                rows.append(compare(version, leaf, pulls, sum(known)))
            elif mine:
                rows.append(row(version, leaf, pulls, None, "无数据",
                                mine[0].get("rewardNote") or "解包数据集没有可确认的奖励"))
            elif acts:
                # 同名活动不在本版本开始:开放期跨到本版本的(战争回响)是无数据,
                # 其余是快照未含
                span = [a for a in acts
                        if _overlaps(a, *version_windows()[version])]
                if span:
                    note = span[0].get("rewardNote") or "解包数据集没有可确认的奖励"
                    rows.append(row(version, leaf, pulls, None, "无数据", note))
                else:
                    others = sorted({version_of((a.get("time") or {}).get("start")) or "?"
                                     for a in acts})
                    rows.append(row(version, leaf, pulls, None, "源未含",
                                    f"数据集里同名活动只有 {'、'.join(others)} 的,快照未含本期"))
            else:
                rows.append(row(version, leaf, pulls, None, "源未含",
                                "解包数据集里没有同名活动(快照已移除或名称不一致)"))
    return rows


def uncovered_activities(data: dict[str, list[dict]]) -> list[dict]:
    """数据集里有可确认的奖励、开始于表内版本窗口,却没有任何版本的条目引用的活动
    (同名活动取首期,复刻 / 常驻化不重复列)。多半已计入别的类别(如版本末签到计入
    「预热签到」),列出来供核对,不自动入表。"""
    listed: set[str] = set()
    for supply in SUPPLY.values():
        for group in ("常驻任务", "限时任务"):
            names = supply.categories.get(group)
            if isinstance(names, dict):
                listed.update(names)
                listed.update(name.partition("·")[0] for name in names)
    first: dict[str, dict] = {}
    for a in sorted(data["activities"], key=lambda a: (a.get("time") or {}).get("start") or ""):
        first.setdefault(a.get("name") or "", a)
    out = []
    for name, a in first.items():
        pulls = _source_pulls(a)
        version = version_of((a.get("time") or {}).get("start"))
        if (name in listed or name.removesuffix("签到") in listed or not pulls
                or a.get("panel") in NOT_VERSION_TASK_PANELS
                or a.get("panel") == "ActivityCharacterGuideLine" or version is None):
            continue
        out.append({"version": version, "name": name, "pulls": pulls,
                    "start": ((a.get("time") or {}).get("start") or "")[:10],
                    "status": a.get("rewardStatus"),
                    "note": "签到活动:当期凭证计入「当期凭证」,版本末签到的 500 玉计入"
                            "「预热签到」,未逐项列入限时任务"
                    if a.get("panel") == "ActivityCharSignCommon" else ""})
    return out


def check_report(data: dict[str, list[dict]]) -> tuple[str, int]:
    """对拍报告(Markdown 表 + 小结)与「不一致」条数。"""
    rows = check_rows(data)
    lines = ["| 版本 | 条目 | 表(抽) | 解包(抽) | 状态 | 说明 |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {r['version']} | {r['leaf']} | {_fmt(r['table'])} | "
              f"{_fmt(r['source']) if r['source'] is not None else '—'} | {r['status']} | {r['note']} |"
              for r in rows]
    counts = {s: sum(1 for r in rows if r["status"] == s)
              for s in ("一致", "不一致", "已说明", "无数据", "源未含")}
    lines.append("\n小结:" + "、".join(f"{s} {n}" for s, n in counts.items())
                 + "。「无数据」「源未含」不是 0,表里沿用手工值。")
    extra = uncovered_activities(data)
    lines.append(f"\n数据集有奖励、表的限时任务没列的活动({len(extra)} 个,"
                 "多已计入别的类别,供核对):")
    lines += [f"  {e['version']} {e['start']} {e['name']} {_fmt(e['pulls'])} 抽"
              + (f" —— {e['note']}" if e["note"] else "")
              for e in extra]
    return "\n".join(lines), counts["不一致"]


def run_check() -> None:
    """控制台打印对拍报告;有不一致的条目时以非零状态退出。"""
    data = load_tasks()
    if data is None:
        raise SystemExit("未找到 data/tasks(任务与活动数据集),先运行 enddata collection tasks")
    text, bad = check_report(data)
    print("供给表 × 解包数据集对拍 · 单位 = 限定抽(解包 = 嵌晶玉 + 特许 / 当期凭证,"
          "取自 data/tasks;一致 = 各数据源实锤)")
    print(text)
    if bad:
        raise SystemExit(f"{bad} 条不一致")


def main(caliber: str | None = None, include: str = "", exclude: str = "",
         detail: bool = False, check: bool = False) -> None:
    """控制台打印供给表(类别 × 版本,单位 = 限定抽)与各预设口径的逐版本 / 累计抽数。
    给了 caliber / include / exclude 时,类别表只列口径内的条目,并加「当前取舍」行;
    detail=True 时列出任务组内的各项(任务 / 活动名称);check=True 改为打印与解包
    数据集的对拍报告(run_check)。"""
    if check:
        run_check()
        return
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
        *_rows(picked, detail),
    ]))
    calibers = [(name, _cells([method(s) for s in SUPPLY.values()]))
                for name, method in VersionSupply.CALIBERS.items()]
    if caliber is not None or inc or exc:
        calibers.append(("当前取舍", _cells([sum(p.values(), 0.0) for p in picked.values()])))
    print(_markdown("口径", "累计", calibers))
