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


def daily_weekly(days: int) -> float:
    """日常 + 周常回填(限定抽):200 玉/天 + 500 玉/周(周数 = ⌈天数 ÷ 7⌉)。"""
    return (days * 200 + (days + 6) // 7 * 500) / JADE_PER_PULL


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
        "常驻任务",       # 任务组:解包任务表逐个任务(名称 / 分类 / 数额取 data/tasks),
                          # 条目名 =「主线任务 / 探索任务 / 支线任务 / 委托·任务名」
                          # (叙事活动列在限时任务)
        "限时任务",       # 任务组:解包活动逐个活动(活动档案颗粒度:签到 / 试炼 / 叙事 /
                          # 网页 / 常驻分项各一笔,名称取 data/tasks)
        "探索",           # 宝箱 / 醚质(图上「宝箱醚质」;1.0–1.2 另含一图流的地图探索、
                          # 模拟空间、蚀像寻遗刻度)
        "基建",           # 地区建设
        "邮件",           # 更新补偿 / 答谢礼 / 玩家调研问卷(图上「邮箱」)
        "杂项",           # boss / 淤积点首通、简易制作、情报收集等一次性内容(1.0–1.2 另有
                          # 行动手册 / 简制手册 / 兑换码 / 权限等阶奖励 / 档案采集 /
                          # 四号谷地维修设备;1.3 含隐藏成就「小兽的赠礼」)
        "信用商店",
        "特许凭证",       # 特许寻访凭证,1 张 = 1 抽(非活动来源:公测启程答谢礼)
        "集成配额交易",   # 每期限定 / 联合池可特惠兑换当期凭证 5 / 池(非活动;签到送的
                          # 当期凭证按签到活动逐条列入限时任务)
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
# 来源一(任务组)= 解包任务 / 活动数据集(data/tasks,enddata collection tasks)+ 官方
# 「版本更新说明」定版本归属(endfield.hypergryph.com/news/<编号>,接口 web-news.
# hypergryph.com/api/bulletin/<编号>;当前版本另见官网首页「版本日历」):1.1 = 6003、
# 1.2 = 9343、1.3 = 0439、1.4 = 9335、1.5 = 2653、1.6 = 6094、1.7 = 5979;个别活动
# 另有单独公告(如「长耳兽之旅」同庆活动说明 = 0435);1.0 的「零号委托」版本内容说明
# (4796)正文是四张长图(无文本层,数值只有凭证张数),另有「宏福贺新春」系列活动说明
# (2660)。
#   · 1.0 公告 4796 写明:主线开放至「第二章 – 进程II – 无患之患」;四个叙事活动各是
#     「完成支线任务「…」」;三期限定寻访各配一个签到活动(「行火留烬」「灵动信使」
#     「异彩斑斓」,各给当期寻访凭证 ×5)和一期作战演练;给嵌晶玉的活动有卡莉的谷地
#     童话(拍照)、密境行者(解谜,02-24 起常驻)、烟光武陵(引入)、丰碑留名·旧创
#     (奖励随影拓丰碑「大地的弃子」「无机造物」系列更新),另有新手活动「唤醒签到」
#     「权限等阶奖励」、常驻玩法「蚀像寻遗」(行动刻度)与「协议通行证·唤醒」。
#   · 常驻任务逐个任务录入(2026-12-21 按解包任务表重排):名称 / 分类 / 数额全部取
#     data/tasks 的任务条目(主线按源石折算,1 源石 = 75 玉),与公告 / 一图流不同的以解包
#     为准(1.0「职责所在」「封装扩容5」「余波暂平」的数额;1.2 同袍 / 重逢故人、1.4
#     刀剑无名·其一、1.6 开画大吉、1.7 重建家园的分类按解包任务页签;一图流的错字与
#     公告的「其N」写法按解包名称统一)。分类前缀 = 解包任务页签 kind(主线任务 /
#     探索任务 / 支线任务);蚀像寻遗的委托(任务页签「其他」,missionType 8,奖励在
#     委托表)记作「委托·委托名」;主线剧情里的隐藏任务(1.0「准备工作」、1.2「破阵」,
#     missionType 4)归「主线任务」。版本归属:1.1–1.7 取公告「全新剧情」一节的任务
#     名单,1.0 公告不列任务名单,取一图流逐项清单(任务名 / 数额逐条对解包后按解包
#     录入);「寻找莫莉」「重建指挥部·其一」「能量清淤」一图流漏列,按同组任务补列;
#     蚀像寻遗的版本委托(解包 3 个同名「蚀像寻遗」各 300 玉,分不清哪版)按一图流的
#     版本标记 1.0–1.2 各记一笔,1.0 另含引导任务 100 玉。
#   · 限时任务按 data/tasks 活动档案的颗粒度逐个活动录入(每个活动条目一笔,名称
#     取解包活动名):签到活动(行火留烬签到等送当期凭证 5 张,各记 5 抽)、作战演练
#     (同一版本多期,记作「作战演练·<卡池名>」,池名由活动 timeId 对应 gacha.POOLS)、
#     叙事活动(干员叙事任务链,公告写明是支线任务、页面下线后仍可完成;每个 600 玉,
#     记作活动名一笔,如「离群之狼」「燃尽记忆之灰」「爱，呐喊和原型机」「信使的信」
#     「红骑士」「以拳问心」「亡者之舞」「如同流星飞越边界」「雾隐冬梦深林中」「归野」
#     「蜜饼是我的祈愿」;链内其余各章如「晨星降临」自身无玉,不列)、网页活动、挑战
#     与引导活动等。常驻活动按内容拆到各版:「密境行者·<空间组>」的解包条目不给合计,
#     按空间组的副本首通奖励之和,与公告一致;「战争回响」按公告逐赛季合计(解包无开放
#     时间);版本末预热签到(清波将起签到等 500 玉,开放于上一版最后一周)归下一版。
#     解包里活动结束后的常驻继承版本(timeunlimited:1.6「挽弓试炼」0.6 抽、1.7「烟火
#     生缘」0.8 抽、1.8「阵列建设」0.72 抽)是原限时活动的剩余可领部分,不重复计入。
#   · 数量:1.4–1.7 公告写明各活动的嵌晶玉,直接采用;1.0–1.3 公告多只写「累计可
#     获得【嵌晶玉】…等奖励」,取社区逐项数(1.0–1.2 取一图流终末地攒抽计算器的
#     逐项明细 ef.yituliu.cn/tools/gacha-calculator,1.3 取主源逐项图、源石按一图流
#     补足)。活动档案页
#     end.fffdan.com/archive/activities 的奖励列,早期版本是总览 rewardId 占位值
#     (1 玉)或缺失(签到 / 阶段表里没有),本表一律以解包阶段 / 任务链 / 公告为准,
#     不采用该页的奖励列:签到活动送的当期凭证按 1 张 = 1 抽逐活动计入限时任务;
#     集成配额交易(每期限定 / 联合池可特惠兑换当期凭证 5 张)不是活动,记「集成
#     配额交易」;公测启程答谢礼 10 张特许凭证记「特许凭证」。
#   · 一图流的名称与官方不一致处按官方 / 解包改正(兽吼 → 兽犼、刻宇铭星 → 镌宇铭星·
#     留影、愤声 → 忿声、影拓丰碑·灼痛疤痕 → 丰碑留名·炽痕、长耳兔之旅 → 长耳兽之旅;
#     1.0 的再次启程 / 临战修整 / 四方会谈 / 基地前站 / 晚安大树 → 再度启程 /
#     临战休整 / 四方会议 / 基建前站 / 晚安，大树;影拓丰碑两系列 → 丰碑留名·旧创)。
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
# 录入规则:合计始终由各类相加得出,不接受「给定合计再回推余额」的写法,也不设「未分项」
# 过渡项 —— 1.0–1.3 的分项已全部归入各类。任务组之外的类别统一为数值(1.0–1.2 的分项
# 明细写在注释里);1.0–1.2 莫氏只有统计表,其余类别按一图流逐项拆(ef.yituliu.cn):
# 信用商店按 12.5 玉/天 × 版本天数回填,特许凭证取一图流(1.0 公测启程答谢礼 10 张),
# 日常周常按版本天数回填(日常 200 玉/天 + 周常 500 玉/周,周数 = ⌈天数 ÷ 7⌉),
# 通行证按主源口径约 1400 玉/版(取 2.778 抽,同 1.3 / 1.5),「地区探索与建设」的地图 /
# 醚质 / 模拟空间 / 蚀像寻遗刻度与储藏箱归「探索」,地区建设等级 / 据点防御归「基建」
# (四号谷地部分按一图流 1.0 的 Q 项补全:六张地图含源石共 28.99、醚质阶段1-18 6.45、
# 模拟空间 1.78;地区建设等级 4.4、据点防御 1.12),更新补偿 / 玩家调研问卷归「邮件」,
# 行动手册 / 简制手册 / 兑换码(1.0)与版本前瞻奖励(1.1 起)归「杂项」,权限等阶奖励
# (4500 玉 = 9.0)、档案采集、四号谷地维修设备 / 游戏工具分享也归「杂项」;一图流
# 「其他」里的森空岛签到是游戏外资源,莫氏不统计,不计入。1.3–1.7 其余类别逐项取自
# 莫氏;1.3 逐项图发布于版本上线日、未列源石,分项按一图流补足(藏剑谷地图与醚质
# 共 8 源石已含在探索里),统计表 62 与分项合计的差不再保留。
# 1.5 图上合计写 34229 玉,分项相加为 34219,以分项为准;1.6 含官方追加的 3000 玉
# 邮箱奖励;1.7 为版本初快照(01-06 结束后需按事后统计复核)。
# 交叉核对(口径「零氪」,各家均未计作战演练):一图流终末地攒抽计算器 =
# 261.8 / 93.6 / 110.6 / 77.4 / 108.7 / 74.6 / 88.8 / 67.0;B 站让你爱上学习(不计
# 森空岛签到/信用商店)1.0–1.3 = 262.62 / 93.99 / 111.29 / 75.56;次元啾啾(不计信用
# 商店)1.3 = 77.91、1.4 = 111.88。莫氏较一图流高 0–8 抽:通行证按约 1400 玉/版计
# (一图流 881.75)、周常多计一周、版本末追加的邮件(1.6 差 8 抽主要在此)。
# 本表零氪合计(不含月卡、大月卡、信用商店):1.0–1.7 = 262.8 / 95.2 / 111.2 / 79.4 /
# 110.1 / 77.5 / 97.2 / 67.5;1.0–1.2 拆清后比莫氏统计表(含信用商店)低 0–3 抽,
# 即上面「莫氏较高」的通行证 / 周常口径差,以逐项为准。
# 与解包数据对拍(enddata analysis gacha_pulls --check,数据 = enddata collection tasks
# 产出的 data/tasks):表里的任务(按解包任务页签核对分类、按奖励核对数额,主线按源石
# 折算)与限时任务逐个活动(含签到 / 试炼 / 叙事活动;试炼按池名对 timeId,版本末签到
# 按 v1dN_end 归下一版)逐条对解包,并查解包里给抽却未列入表的任务 / 活动;解包数据集
# 给不出的(刮刮乐、网页活动、战争回响按版本拆分、奖励经兑换商店发放的、公告才写明
# 的)与快照里已被移除的旧活动(1.0 的「宏运连连乐」等)不是 0,表里的手工值照常计入
# —— 数据源是 --depth 1 快照,产物侧累计保留。
SUPPLY: dict[str, VersionSupply] = {
    "1.0": VersionSupply(  # 「零号委托」(公告 4796,正文为四张长图;春节活动另见 2660)
        days=49,
        # 1.0–1.2 莫氏只有统计表:任务之外的类别按一图流逐项明细拆(2026-12-21),
        # 一图流「其他」的森空岛签到是游戏外资源,不计
        日常周常=daily_weekly(49),  # 49 天 × 200 + 7 周 × 500 = 26.6 抽
        通行证=2.778,  # 主源口径约 1400 玉/版(一图流免费档 881.75 玉)
        探索=68.04,  # 武陵:武陵城地图 16.06、景玉谷地图 4.31、醚质阶段1-8 2.55、
                     # 模拟空间 0.72;四号谷地:六图 28.99(枢纽区 9.62、谷地通道 1.25、
                     # 阿伯莉采石场 3.10、源石研究园 4.39、矿脉源区 7.02、供能高地
                     # 3.61,含 22 源石)、醚质阶段1-18 6.45(43 源石)、模拟空间 1.78;
                     # 蚀像寻遗刻度 4.0、储藏箱 3.18
        基建=7.84,  # 武陵:地区建设等级2-6 2.0、据点防御·天王坪援建点1-2级 0.32;
                     # 四号谷地:地区建设等级1-12 4.4(2200 玉)、据点防御 1.12(560 玉)
        邮件=4.9,  # 更新补偿 2.2、玩家调研问卷 2.7
        杂项=48.02,  # 行动手册·节点奖励 18.0、集成工业模拟 2.62、训练/教学 1.2、
                     # 首通 1.75;简制手册 7.55;公测前瞻兑换码 4.3;权限等阶奖励 9.0
                     # (4500 玉);档案采集 3.2(8 × 200 玉);四号谷地维修设备 0.2、
                     # 游戏工具分享 0.2
        信用商店=credit_shop(49),
        特许凭证=10,  # 公测启程答谢礼 10 张(一图流);唤醒签到 12 张在限时任务
        集成配额交易=15,  # 三期限定池各 5:可特惠兑换当期凭证(签到送的 15 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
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
            "探索任务·据点建设·难民暂居处·其三": 0.1, "探索任务·据点防御建设": 0.15,
            "探索任务·帝江号升级维护·一": 0.05, "探索任务·据点部署·重建指挥部": 0.1,
            "探索任务·据点建设·重建指挥部·其一": 0.1,
            "探索任务·据点建设·重建指挥部·其二": 0.1,
            "探索任务·据点建设·重建指挥部·其三": 0.1,
            "探索任务·据点部署·基建前站": 0.1,
            "探索任务·据点建设·基建前站·其一": 0.1,
            "探索任务·据点建设·基建前站·其二": 0.1,
            "探索任务·据点建设·基建前站·其三": 0.1, "探索任务·稼穑不易": 0.08,
            "探索任务·科学兴农": 0.03, "探索任务·据点建设·天王坪援建点·一": 0.05,
            "探索任务·装备精锻": 0.05, "探索任务·回收装备模板箱": 0.05,
            "探索任务·帝江号升级维护·二": 0.05, "探索任务·仓储节点·其一": 0.05,
            "探索任务·仓储节点·其二": 0.05, "探索任务·集成管家": 0.1,
            "探索任务·职责所在": 0.15, "探索任务·照常升起": 0.1,
            "探索任务·古董无人机": 0.1, "探索任务·高空救援": 0.1,
            "探索任务·风雨欲来·终": 0.05, "探索任务·机械救星": 0.05,
            "探索任务·爆破救援": 0.1, "探索任务·消失的爱人": 0.05,
            "探索任务·漏网之虫": 0.1, "探索任务·风雨欲来·枢纽区": 0.05,
            "探索任务·风雨欲来·阿伯莉采石场": 0.05,
            "探索任务·风雨欲来·矿脉源区": 0.05, "探索任务·风雨欲来·供能高地": 0.05,
            "探索任务·幻觉": 0.15, "探索任务·维修总动员": 0.15,
            "探索任务·三脚架之家": 0.06, "探索任务·尘封旧档": 0.15,
            "探索任务·安“桩”不易": 0.08, "探索任务·检修无小事": 0.1,
            "探索任务·水中诡事": 0.1, "探索任务·出师三剑": 0.1,
            "探索任务·钟鸣三到": 0.1, "探索任务·池中宝": 0.1,
            "探索任务·能量清淤": 0.05, "探索任务·生产工业爆炸物": 0.05,
            "探索任务·虫不语·开篇": 0.12, "探索任务·虫不语·摘菱屿": 0.12,
            "探索任务·虫不语·南山": 0.12, "探索任务·虫不语·尾声": 0.15,
            "探索任务·追逐的脚步": 0.2, "探索任务·蚀像寻遗": 0.8,
            "支线任务·无色印记·发现": 0.15, "支线任务·无色印记·探寻": 0.15,
            "支线任务·商路难走": 0.15, "支线任务·生意难做": 0.15,
            "支线任务·好人难寻": 0.15, "支线任务·再访基地": 0.15,
            "支线任务·使命虽小": 0.12, "支线任务·重振士气": 0.12,
            "支线任务·流言蜚语": 0.12, "支线任务·再访基地·终": 0.15,
            "支线任务·希望与代价·其一": 0.15, "支线任务·希望与代价·其二": 0.15,
            "支线任务·帮人帮到底": 0.2, "支线任务·无色印记·揭示": 0.15,
            "支线任务·驰援采石场": 0.3, "支线任务·修复大型起重机": 0.3,
            "支线任务·深层管理区救援": 0.3, "支线任务·环带来客·其一": 0.15,
            "支线任务·环带来客·其二": 0.15, "支线任务·紧急救助": 0.15,
            "支线任务·寻找莫莉": 0.15, "支线任务·晚安，大树·其一": 0.15,
            "支线任务·晚安，大树·其二": 0.15, "支线任务·内部敌人": 0.2,
            "支线任务·机器人之梦": 0.2, "支线任务·驮兽与我": 0.3,
            "委托·像差探索计划Ⅰ": 0.3, "委托·像差探索计划Ⅱ": 0.3,
            "委托·像差探索计划Ⅲ": 0.3, "委托·探索研发·协议稳定2": 0.06,
            "委托·探索研发·协议稳定3": 0.12, "委托·探索研发·协议稳定4": 0.06,
            "委托·探索研发·协议稳定5": 0.12, "委托·探索研发·协议稳定6": 0.06,
            "委托·探索研发·封装扩容2": 0.06, "委托·探索研发·封装扩容3": 0.12,
            "委托·探索研发·封装扩容4": 0.06, "委托·探索研发·封装扩容5": 0.06,
            "委托·探索研发·紊乱耐受1": 0.12, "委托·探索研发·爆炸物携行2": 0.12,
            "委托·转化研发·结核精炼1": 0.2, "委托·作战研发·碎片化医疗": 0.12,
            "委托·作战研发·战术节奏": 0.12, "委托·作战研发·装甲镀层": 0.12,
        },
        限时任务={
            "作战演练·熔火灼痕": 0.2,
            "唤醒签到": 12.0,  # 14 日签到合计 12 张特许寻访凭证(解包)
            "燃尽记忆之灰": 1.2, "离群之狼": 1.2, "行火留烬签到": 5.0,
            "爱，呐喊和原型机": 1.2, "信使的信": 1.2, "作战演练·轻飘飘的信使": 0.2,
            "卡莉的谷地童话": 3.0, "灵动信使签到": 5.0, "烟光武陵": 2.4,
            "丰碑留名·旧创": 4.8,
            "宏运连连乐": 9.64,  # 快照已移除,值取一图流
            "暖笺贺春": 0.72,  # 网页活动,一图流 360 玉
            "作战演练·热烈色彩": 0.2, "密境行者·密境初显": 3.6, "异彩斑斓签到": 5.0,
        },
    ),

    "1.1": VersionSupply(  # 「新潮起,故渊离」
        days=36,
        日常周常=daily_weekly(36),  # 36 天 × 200 + 6 周 × 500 = 20.4 抽
        通行证=2.778,  # 同 1.0(主源口径约 1400 玉/版)
        探索=7.0,  # 清波寨地图 2.83、武陵·醚质阶段9 0.45、武陵·模拟空间 0.24;
                   # 蚀像寻遗刻度 2.4、储藏箱 1.08
        基建=1.36,  # 武陵·地区建设等级7-9 1.2、武陵·据点防御·天王坪援建点3级 0.16
        邮件=6.0,  # 更新补偿 5.4、玩家调研问卷 0.6
        杂项=3.5,  # 版本前瞻奖励 2.0、简制手册 0.46、行动手册·首通 0.35、
                   # 集成工业模拟 0.21、训练/教学 0.08、档案采集·清波寨 0.4
        信用商店=credit_shop(36),
        集成配额交易=10,  # 两期限定池各 5(签到送的 10 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
            "主线任务·风平水不静": 0.3, "主线任务·又是一波起": 0.3,
            "主线任务·逐波向水中": 0.3, "主线任务·水清顽石现": 0.3,
            "主线任务·共饮一江水": 0.15, "主线任务·意外来袭": 0.3,
            "主线任务·深入迷局": 0.3, "主线任务·分道扬镳": 0.45,
            "主线任务·旧泉涸处新潮生": 0.3, "探索任务·据点建设·天王坪援建点·二": 0.1,
            "探索任务·侵蚀中的呼救": 0.15, "探索任务·蚀像寻遗": 0.6,
            "支线任务·泉中客·其一": 0.1, "支线任务·泉中客·其二": 0.2,
            "支线任务·泉中客·其三": 0.05, "支线任务·夺宝奇兵·其一": 0.15,
            "支线任务·夺宝奇兵·其二": 0.1, "支线任务·夺宝奇兵·其三": 0.15,
            "委托·像差探索计划Ⅳ": 0.3, "委托·探索研发·协议稳定7": 0.06,
            "委托·探索研发·协议稳定8": 0.12, "委托·探索研发·封装扩容6": 0.06,
            "委托·作战研发·蓄能爆发": 0.12,
        },
        限时任务={
            "清波将起签到": 1.0, "作战演练·河流的女儿": 0.2,
            "密境行者·行探险窟": 2.4,
            "新手特许赠礼": 10.0,  # 公告:完成指定任务累计可获得特许寻访凭证 ×10
            "泉流无声": 2.4, "清波静流签到": 5.0, "物资供给·开拓节": 2.4,
            "丰碑留名·炽痕": 2.4, "作战演练·狼珀": 0.2, "净流涤尘": 3.2,
            "狼群瑰宝签到": 5.0, "红骑士": 1.2,
            "长耳兽之旅": 0.6,  # 网页活动(公告 0435),解包只有跳转链接
            "生存特训": 3.2,
        },
    ),

    "1.2": VersionSupply(  # 「春晓时」
        days=49,
        日常周常=daily_weekly(49),  # 49 天 × 200 + 7 周 × 500 = 26.6 抽
        通行证=2.778,  # 同 1.0(主源口径约 1400 玉/版)
        探索=13.67,  # 首墩地图 5.11、试验园区地图 2.89、武陵城地图追加 0.54、武陵·醚质
                     # 阶段10-13 1.8、武陵·模拟空间 0.24;蚀像寻遗刻度 1.6、储藏箱 1.49
        基建=2.4,  # 武陵·地区建设等级10-12 1.2、13-15 1.2
        邮件=5.0,  # 更新补偿 4.4、玩家调研问卷 0.6
        杂项=3.91,  # 版本前瞻奖励 2.0、简制手册 0.46、行动手册·首通 0.4、
                    # 集成工业模拟 0.21、训练/教学 0.04、档案采集 0.8(2 × 200 玉)
        信用商店=credit_shop(49),
        集成配额交易=10,  # 两期卡池各 5(签到送的 10 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
            "主线任务·水火不容": 0.45, "主线任务·致命邀约": 0.3,
            "主线任务·自由意志": 0.6, "主线任务·浪白风初起": 0.15,
            "主线任务·阵外潮起声犹震": 0.3, "主线任务·破阵": 0.15,
            "主线任务·当时携手处": 0.3, "主线任务·墙崩因隙": 0.3,
            "主线任务·大器晚成": 0.3, "主线任务·志同道合": 0.45,
            "探索任务·据点建设·心脏修缮站·一": 0.1,
            "探索任务·据点建设·心脏修缮站·二": 0.1, "探索任务·净水节点": 0.1,
            "探索任务·粉丝见面会": 0.1, "探索任务·致后来人": 0.15,
            "探索任务·分忧解难": 0.1, "探索任务·同袍·无名": 0.2,
            "探索任务·同袍·追忆": 0.15, "探索任务·同袍·纪念": 0.05,
            "探索任务·同袍·明天": 0.05, "探索任务·重逢故人·其一": 0.15,
            "探索任务·重逢故人·其二": 0.15, "探索任务·蚀像寻遗": 0.6,
            "支线任务·街角的商店·其一": 0.2, "支线任务·老人与潮·其一": 0.35,
            "支线任务·老人与潮·其二": 0.1, "支线任务·街角的商店·其二": 0.15,
            "支线任务·街角的商店·其三": 0.12, "支线任务·再引春来·其一": 0.18,
            "支线任务·再引春来·其二": 0.05, "支线任务·再引春来·其三": 0.05,
            "委托·像差探索计划Ⅴ": 0.3, "委托·像差探索计划Ⅵ": 0.3,
            "委托·探索研发·协议稳定9": 0.12, "委托·探索研发·协议稳定10": 0.06,
            "委托·探索研发·封装扩容7": 0.06, "委托·探索研发·封装扩容8": 0.12,
            "委托·探索研发·紊乱耐受2": 0.12, "委托·转化研发·结核精炼2": 0.2,
            "委托·作战研发·能量捕获": 0.12, "委托·作战研发·应力回馈": 0.12,
        },
        限时任务={
            "潮起武陵签到": 1.0, "作战演练·春雷动,万物生": 0.2, "春雷醒物签到": 5.0,
            "焕新月卡赠礼": 12.0,  # 公告最多 6000 玉(30 天);解包 32 个阶段日为 6400 玉
            "镇绥蚀海": 2.4, "镌宇铭星·留影": 1.8, "镌宇铭星签到": 1.0,
            "集成援助·掌中救星": 3.2,  # 奖励经兑换商店发放;一图流 1600 玉
            "丰碑留名·秽流": 2.4, "息壤妙用": 2.4, "流光庆时签到": 5.0,
            "物资供给·武陵特厨": 2.4,
        },
    ),

    "1.3": VersionSupply(  # 「寻遗散记」(BV1SU766CEon 逐项图;活动数量取一图流)
        days=41,
        # 逐项图未列源石:藏剑谷地图(2 源石)与醚质阶段14-15(6 源石)按一图流已含在
        # 探索里;统计表 62 比逐项合计(含作战演练 / 解包差额)高出的 1.57 抽无逐项
        # 来源,不再记「未分项」
        日常周常=22.8, 通行证=2.778, 探索=4.37, 基建=1.2, 邮件=7.8,
        杂项=1.55,  # 含「小兽的赠礼」0.12(藏剑谷隐藏成就,非任务;解包任务表里没有)
        信用商店=1.05,
        集成配额交易=10,  # 两期卡池各 5(签到送的 10 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
            "探索任务·据点建设·天王坪援建点·三": 0.1, "探索任务·古崖论剑": 0.15,
            "探索任务·选剑演武": 0.15, "支线任务·藏剑于谷": 0.48,
        },
        限时任务={
            "寻奇探幽签到": 1.0, "以拳问心": 1.2, "作战演练·拳出无悔": 0.2,
            "寻剑幽谷": 2.4, "拳与心合签到": 5.0, "演武集算": 2.4,
            "危机合约 重燃测试作战": 4.0, "亡者之舞": 1.2, "作战演练·逐罪者": 0.2,
            "夜趋逐罪签到": 5.0, "丰碑留名·忿声": 2.4, "卡莉的武陵童话": 3.0,
        },
    ),

    "1.4": VersionSupply(  # 「向渊行」(公告 9335;BV1xR4X68EVJ 逐项图)
        days=48,
        日常周常=26.2, 通行证=2.85, 探索=10.76, 基建=3.33, 邮件=6.6, 杂项=2.73,
        信用商店=1.2,
        集成配额交易=10,  # 两期卡池各 5(签到送的 10 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
            "主线任务·长风破浪": 0.75, "主线任务·归途之始": 0.3,
            "主线任务·谈剑问迹": 0.3, "主线任务·物非人是": 0.3,
            "主线任务·异乡归人": 0.3, "主线任务·拨云见日": 0.3,
            "主线任务·“归途”": 0.3, "主线任务·余晖未却": 0.3,
            "探索任务·据点建设·心脏修缮站·三": 0.1,
            "探索任务·据点部署·盈天台建设站": 0.1,
            "探索任务·据点建设·盈天台建设站·一": 0.1,
            "探索任务·据点建设·盈天台建设站·二": 0.1, "探索任务·填隙柱地": 0.45,
            "探索任务·刀剑无名·其一": 0.1, "探索任务·观蚀影记": 0.1,
            "探索任务·往日珍瑰": 0.1, "支线任务·刀剑无名·其二": 0.1,
            "支线任务·刀剑无名·其三": 0.1, "支线任务·有家难奔": 0.1,
            "支线任务·悲伤总无声": 0.1, "支线任务·月往日来": 0.2,
        },
        限时任务={
            "北行险境签到": 1.0, "作战演练·临渊望北": 0.2, "北观禁土": 2.4,
            "宏运连连乐": 10.0,  # 刮刮乐:客户端表无奖励,公告与一图流
            "密境行者·六方巧境": 2.4, "战争回响": 1.6, "相伴赠礼": 6.0,
            "踞渊北眺签到": 5.0, "炽燃！竞技大会！": 2.4, "丰碑留名·兽犼": 2.4,
            "作战演练·晨星于此闪耀": 0.2,
            "如同流星飞越边界": 1.2,  # 叙事活动(干员叙事任务链);链首「晨星降临」自身无玉不列
            "明耀晨星签到": 5.0, "根脉奇境": 3.2,
        },
    ),

    "1.5": VersionSupply(  # 「雪凇幽梦」(公告 2653;BV1Jeac6DEDn 逐项图)
        days=43,
        日常周常=24.6, 通行证=2.778, 探索=6.65, 基建=1.36, 邮件=7.0, 杂项=1.65,
        信用商店=1.1,
        集成配额交易=5,  # 一期卡池 5(签到送的 5 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
            "探索任务·据点建设·盈天台建设站·三": 0.1, "探索任务·钟鸣人归": 0.3,
            "探索任务·悬崖下的靶场": 0.15, "支线任务·命运的明示": 0.15,
            "支线任务·终其一生": 0.4,
        },
        限时任务={
            "深林覆雪签到": 1.0, "作战演练·冬猎": 0.2, "战争回响": 1.2,
            "镞砺括羽签到": 5.0, "雪降深林": 2.4, "雾隐冬梦深林中": 1.2,
            "挽弓试炼": 2.4, "集成援助·泡泡出击": 3.2, "于钟鸣的旧城": 2.4,
            "融合！山团团！": 0.6,  # 网页活动(公告 300 玉)
            "跑者运动会": 2.4, "陵水渡秋签到": 3.0, "丰碑留名·刻影": 2.4,
        },
    ),

    "1.6": VersionSupply(  # 「丹青渡」(公告 6094;BV1mEJ16xESz 置顶逐项图,版本末)
        days=41,
        日常周常=22.4, 通行证=2.802, 探索=9.79, 基建=1.2, 邮件=12.2, 杂项=2.16,
        信用商店=1.0,
        集成配额交易=10,  # 两期限定池各 5(签到送的 10 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
            "主线任务·入丹青": 0.45, "主线任务·知兴衰": 0.45,
            "主线任务·见纵横": 0.45, "主线任务·洞我执": 0.6, "主线任务·着新墨": 0.45,
            "探索任务·奇闻满地跑": 0.15, "探索任务·后目的地": 0.15,
            "探索任务·农植自动化改造": 0.04, "支线任务·开画大吉": 0.1,
            "支线任务·缘缘庄经营·其一": 0.06, "支线任务·缘缘庄经营·其二": 0.06,
            "支线任务·缘缘庄经营·其三": 0.06, "支线任务·无终之恋": 0.25,
            "支线任务·前缘再续": 0.15, "支线任务·纪念日": 0.2,
        },
        限时任务={
            "天地墨显签到": 1.0, "万物有灵签到": 5.0, "作战演练·万物更新": 0.2,
            "墨分诸彩": 2.4, "密境行者·画外遗光": 2.4, "战争回响": 1.2,
            "烟火生缘": 2.0, "丰碑留名·魇林": 2.4, "卡莉的芳菲童话": 3.0,
            "百趣演武": 2.4,
            "予众魂的新光影": 0.6,  # 网页活动(公告 300 玉)
            "作战演练·烟火邀星河": 0.2, "危机合约 浸蓝测试作战": 4.0, "归野": 1.2,
            "星河共我签到": 5.0,
        },
    ),

    "1.7": VersionSupply(  # 「穿越甚大蘑境与你相逢」(公告 5979;BV1j9ykzGEKs 置顶图,
        days=42,  # 版本初快照)
        日常周常=23.2, 通行证=2.802, 探索=4.99, 基建=1.57, 邮件=6.2, 杂项=1.26,
        信用商店=1.05,
        集成配额交易=5,  # 一期卡池 5(签到送的 5 张在限时任务)
        常驻任务={  # 逐个任务按解包任务表录入:名称 / 分类 / 数额均取 data/tasks
            # (分类前缀 = 解包任务页签 kind;蚀像寻遗委托记「委托」,主线隐藏剧情任务
            # 归「主线任务」;叙事活动(干员叙事)列在限时任务)
            "探索任务·重建家园·其一": 0.1, "探索任务·重建家园·其二": 0.1,
            "探索任务·重建家园·其三": 0.1, "探索任务·走近巨菇": 0.15,
            "支线任务·醉后派对": 0.4,
        },
        限时任务={
            "蕈属集群签到": 1.0, "作战演练·锻砧、行囊与蜜糖": 0.2,
            "密境行者·菌类秘事": 1.2, "战争回响": 1.2, "漫野探奇签到": 5.0,
            "蘑菇！蕈类！真菌！": 2.4, "蜜饼是我的祈愿": 1.2,
            "阵列建设：旧伤弥合": 2.0, "丰碑揭示·暴虐": 2.4,
            "“幸运萝卜”的妙趣游乐": 2.0, "方兴！竞技大会！": 2.4,
            "分拣吧！管礼员": 0.6,  # 网页活动(公告 300 玉)
        },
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
_MAIN_MISSION = re.compile(r"e\d+m\d+")  # 主线任务 id(e1m1 / e11m2 / e1m9d5 …)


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


def _mission_group(m: dict) -> str:
    """任务在供给表里的分类前缀:解包任务页签 kind(主线任务 / 探索任务 / 支线任务);
    蚀像寻遗的委托(missionType 8,页签「其他」,奖励在委托表)记「委托」;主线剧情里的
    隐藏任务(missionType 4,id 为 e\d+m\d+ 的「准备工作」「破阵」)归「主线任务」。"""
    if m.get("delegate"):
        return "委托"
    if m.get("kind") != "其他":
        return m["kind"]
    if m.get("missionType") == 4 and _MAIN_MISSION.match(m.get("id") or ""):
        return "主线任务"
    return m["kind"]


def _overlaps(entry: dict, lo: _date, hi: _date) -> bool:
    """活动的开放期是否与版本窗口 [lo, hi) 有交集(长期活动 end 为空)。"""
    time = entry.get("time") or {}
    if not time.get("start"):
        return False
    start = _date.fromisoformat(time["start"][:10])
    return start < hi and (time.get("end") is None
                           or _date.fromisoformat(time["end"][:10]) >= lo)


_PREHEAT_SIGNIN = re.compile(r"^activity_checkin_v1d(\d+)_end$")


def _activity_version(entry: dict) -> str | None:
    """活动归哪个版本:按开放时间落版本窗口;版本末预热签到(v1dN_end,开放于上一版
    最后一周)归下一版(与供给表「预热签到」口径一致)。"""
    m = _PREHEAT_SIGNIN.match(entry.get("id") or "")
    if m:
        nxt = f"1.{int(m.group(1)) + 1}"
        return nxt if nxt in VERSION_START_DATES else None
    return version_of((entry.get("time") or {}).get("start"))


def _trial_pool(entry: dict) -> str | None:
    """作战演练活动对应的卡池名:timeId = time_<池 id>(如 time_special_1_4_1),
    池 id / 名取自 gacha.POOLS。"""
    m = re.match(r"time_(special|joint)_(.+)$", entry.get("timeId") or "")
    if not m:
        return None
    from analysis import gacha  # 延迟导入:gacha 反向依赖本模块
    pool_id = f"{m.group(1)}_{m.group(2)}"
    return next((p.name for pools in gacha.POOLS.values() for p in pools
                 if p.pool_id == pool_id), None)


def check_rows(data: dict[str, list[dict]]) -> list[dict]:
    """供给表的任务组 / 限时任务逐条对照解包数据集。

    每行 {version, leaf, table, source, status, note};source = 解包数据集给的限定抽
    (None = 给不出)。status:一致 / 不一致 / 无数据(数据集有该条目但没有可确认的奖励:
    网页活动、服务器下发、只有一部分)/ 源未含(快照里没有,多为已被移除的旧活动或
    表里的名称数据集对不上)/ 已说明(不一致,但 CHECK_ACCEPTED 登记了原因)。数据集给
    不出的条目不是 0,表里的手工值照常计入。任务条目还核对分类前缀(见 _mission_group);
    同名任务在几个版本各记一笔、解包里又分不清版本的(蚀像寻遗的版本委托),并成一行按
    各版之和核对;「密境行者·<空间组>」按空间组副本的首通奖励之和核对。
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
        """按表里的活动名取数据集条目:官方名称不带「签到」两字时补上再找(陵水渡秋);
        「作战演练·<池名>」按池名对 timeId 对应的试炼活动。"""
        if name.startswith("作战演练·") and name not in activities:
            pool = name.partition("·")[2]
            return [a for a in data["activities"]
                    if a.get("panel") == "ActivityCharacterTrial"
                    and _trial_pool(a) == pool]
        return activities.get(name) or activities.get(name + "签到") or []

    rows = []
    for version, supply in SUPPLY.items():
        tasks = supply.categories.get("常驻任务")
        if isinstance(tasks, dict):
            for leaf, pulls in tasks.items():
                kind, _, name = leaf.partition("·")
                hits, vers = missions.get(_named(name)), listed[_named(name)]
                if hits and len(hits) > 1 and len(vers) > 1:
                    # 解包里的同名任务分不清属于哪一版:记在首个版本,按各版之和对合计
                    if vers[0][0] != version:
                        continue
                    table = sum(p for _, p in vers)
                    source = sum(_source_pulls(m) or 0.0 for m in hits)
                    groups = {_mission_group(m) for m in hits}
                    ok = abs(source - table) < 0.005 and kind in groups
                    note = f"解包里 {len(hits)} 个同名任务分不清版本,按各版之和核对"
                    if kind not in groups:
                        note += f";分类不符:解包归「{'、'.join(sorted(groups))}」"
                    rows.append(row("+".join(v for v, _ in vers), f"常驻任务.{leaf}", table,
                                    source, "一致" if ok else "不一致", note))
                    continue
                if hits:  # 任务(含主线:按奖励里的源石折算)
                    res = compare(version, f"常驻任务.{leaf}", pulls,
                                  sum(_source_pulls(m) or 0.0 for m in hits))
                    groups = {_mission_group(m) for m in hits}
                    if kind not in groups:
                        res["status"] = "不一致"
                        res["note"] = f"分类不符:解包归「{'、'.join(sorted(groups))}」"
                    rows.append(res)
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
                # 「密境行者·六方巧境」这类:表名 = 活动·空间组,数据集挂在活动条目下;
                # 空间组按组长名聚合(一个系列组一条),合计 = 各副本首通奖励之和
                prefix, _, group = name.partition("·")
                parent = next((a for a in activities.get(prefix, []) if any(
                    g.get("name") == group for g in a.get("spaceGroups") or [])), None)
                if parent:
                    source = sum(_source_pulls(d.get("firstPass") or {}) or 0.0
                                 for g in parent.get("spaceGroups") or []
                                 if g.get("name") == group
                                 for d in g.get("dungeons") or [])
                    rows.append(compare(version, leaf, pulls, source))
                    continue
            mine = [a for a in acts if _activity_version(a) == version]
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
                    others = sorted({_activity_version(a) or "?" for a in acts})
                    rows.append(row(version, leaf, pulls, None, "源未含",
                                    f"数据集里同名活动只有 {'、'.join(others)} 的,快照未含本期"))
            else:
                rows.append(row(version, leaf, pulls, None, "源未含",
                                "解包数据集里没有同名活动(快照已移除或名称不一致)"))
    return rows


def uncovered_activities(data: dict[str, list[dict]]) -> list[dict]:
    """数据集里有可确认的奖励、开始于表内版本窗口,却没有任何版本的条目引用的活动
    (同名活动取首期,复刻 / 常驻化不重复列)。多半已计入别的类别(如版本末签到、
    试炼 / 叙事活动已逐条列入限时任务),列出来供核对,不自动入表。"""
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
        version = _activity_version(a)
        if (name in listed or name.removesuffix("签到") in listed or not pulls
                or a.get("panel") in NOT_VERSION_TASK_PANELS or version is None):
            continue
        out.append({"version": version, "name": name, "pulls": pulls,
                    "start": ((a.get("time") or {}).get("start") or "")[:10],
                    "status": a.get("rewardStatus"),
                    "note": "签到活动(未列入限时任务)"
                    if a.get("panel") == "ActivityCharSignCommon" else ""})
    return out


def uncovered_missions(data: dict[str, list[dict]]) -> list[dict]:
    """解包任务里给抽(嵌晶玉 / 源石 / 凭证)却没有任何版本的任务 / 活动条目引用的任务:
    按名称对表内条目(常驻任务按任务名;叙事活动按限时任务里的活动名,链内任务按活动
    的 missionIds 覆盖)。无名任务(隐藏任务)列 id 供核对;列出来供核对,不自动入表。"""
    listed: set[str] = set()
    for supply in SUPPLY.values():
        tasks = supply.categories.get("常驻任务")
        if isinstance(tasks, dict):
            listed.update(_named(k.partition("·")[2]) for k in tasks)
        limited = supply.categories.get("限时任务")
        if isinstance(limited, dict):
            listed.update(limited)
            listed.update(k.partition("·")[0] for k in limited)
    chain_ids: set[str] = set()
    for a in data.get("activities") or []:
        if a.get("panel") == "ActivityCharacterGuideLine" and a.get("name") in listed:
            chain_ids.update(a.get("missionIds") or [])
    out = []
    for m in data["missions"]:
        pulls = _source_pulls(m)
        if not pulls:
            continue
        name = m.get("name")
        if (name and _named(name) in listed) or m.get("id") in chain_ids:
            continue
        out.append({"id": m.get("id"), "name": name, "kind": _mission_group(m),
                    "pulls": pulls,
                    "note": "" if name else "解包里的隐藏任务,无名称,未列入表"})
    return out


def check_report(data: dict[str, list[dict]]) -> tuple[str, int]:
    """对拍报告(Markdown 表 + 小结 + 未列入表的任务 / 活动)与「不一致」条数。"""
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
    extra_m = uncovered_missions(data)
    lines.append(f"\n解包任务里给抽、表的常驻任务没列的任务({len(extra_m)} 个,供核对):")
    lines += [f"  {m['id']} {m['name'] or '—'} {m['kind']} {_fmt(m['pulls'])} 抽"
              + (f" —— {m['note']}" if m["note"] else "")
              for m in extra_m]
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
