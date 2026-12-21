"""gacha_count_pulls 测试:VersionSupply 的录入校验与取舍规则 / 各口径方法之间的关系 /
逐项之和回到来源合计 / 与解包数据集的对拍 / gacha 全勤对照与本表一致。纯数据与算术,
对拍用内存里构造的数据集;已构建 data/tasks 时另外顺带对拍一次真实数据集(未构建则跳过)。

运行:poetry run pytest tests/test_gacha_count_pulls.py -q
"""

from __future__ import annotations

import pytest

from analysis import gacha
from analysis import gacha_count_pulls as supply
from analysis.gacha_count_pulls import (
    BIG_MONTHLY_CARD,
    MONTHLY_CARD_PER_DAY,
    SUPPLY,
    VersionSupply,
    _activity_version,
    _mission_group,
    _rows,
    _trial_pool,
    check_report,
    check_rows,
    credit_shop,
    daily_weekly,
    uncovered_activities,
    uncovered_missions,
    version_of,
    version_windows,
)

# 不含月卡两类的合计(含信用商店,四舍五入)
NO_CARD_TOTAL = {"1.0": 264, "1.1": 96, "1.2": 112, "1.3": 80, "1.4": 111,
                 "1.5": 78, "1.6": 98, "1.7": 68}
# 口径「零氪」的逐版本取值(四舍五入,含信用商店);任务与活动经解包数据集逐条核对
F2P_TOTAL = {"1.0": 264, "1.1": 96, "1.2": 112, "1.3": 80, "1.4": 111, "1.5": 78,
             "1.6": 98, "1.7": 68}


def _rounded(pulls: dict[str, float]) -> dict[str, int]:
    return {v: round(n) for v, n in pulls.items()}


def test_table_categories_registered() -> None:
    assert list(SUPPLY) == ["1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7"]
    assert all(set(s.categories) <= set(VersionSupply.CATEGORIES) for s in SUPPLY.values())
    assert [s.days for s in SUPPLY.values()] == [49, 36, 49, 41, 48, 43, 41, 42]
    # 探索 / 基建 / 邮件 / 杂项各版都按逐项表录成 {名称: 抽},不写汇总数
    assert all(isinstance(s.categories[c], dict)
               for s in SUPPLY.values() for c in ("探索", "基建", "邮件", "杂项"))
    # 日常周常 / 信用商店:各版都按版本天数用同一公式回填
    for s in SUPPLY.values():
        assert s.count("日常周常") == pytest.approx(daily_weekly(s.days))
        assert s.count("信用商店") == pytest.approx(credit_shop(s.days))


def test_items_sum_to_expected_totals() -> None:
    without_cards = {v: s.count(exclude=("月卡", "大月卡")) for v, s in SUPPLY.items()}
    assert _rounded(without_cards) == NO_CARD_TOTAL
    assert _rounded({v: s.f2p_pulls() for v, s in SUPPLY.items()}) == F2P_TOTAL


def test_no_unsorted_balance() -> None:
    """合计 = 各类相加,没有「给定合计回推余额」的入口,也不再保留「未分项」过渡项。"""
    assert "未分项" not in VersionSupply.CATEGORIES
    assert not [v for v, s in SUPPLY.items() if "未分项" in s.categories]
    for s in SUPPLY.values():
        expected = sum(sum(x.values()) if isinstance(x, dict) else x
                       for x in s.categories.values())
        assert s.count(exclude=("月卡", "大月卡")) == pytest.approx(expected)


def test_task_groups_use_dataset_names() -> None:
    s14 = SUPPLY["1.4"]
    tasks = s14.categories["常驻任务"]
    # 常驻任务逐个任务录入:名称 / 分类 / 数额取解包任务表(data/tasks);解包把
    # 「刀剑无名·其一」归探索页签、写「·其一」,与公告的「支线任务」「·一」不同
    assert isinstance(tasks, dict) and len(tasks) == 21
    assert set(tasks) >= {
        "主线任务·归途之始", "探索任务·填隙柱地", "探索任务·刀剑无名·其一"}
    assert "支线任务·如同流星飞越边界" not in tasks      # 叙事活动列在限时任务
    assert s14.count("限时任务.宏运连连乐", "限时任务.相伴赠礼") == pytest.approx(16.0)
    assert s14.permanent_pulls() == pytest.approx(4.6)
    assert s14.limited_pulls() == pytest.approx(43.0)
    # 限时任务按活动档案逐活动录入:作战演练按池名拆开、签到逐个计、叙事活动也是活动
    assert s14.count("限时任务.作战演练·临渊望北", "限时任务.作战演练·晨星于此闪耀"
                     ) == pytest.approx(0.4)
    assert s14.count("限时任务.如同流星飞越边界") == pytest.approx(1.2)
    s10 = SUPPLY["1.0"]
    assert s10.count("限时任务.作战演练·熔火灼痕", "限时任务.作战演练·轻飘飘的信使",
                     "限时任务.作战演练·热烈色彩") == pytest.approx(0.6)
    assert s10.count("限时任务.行火留烬签到", "限时任务.灵动信使签到",
                     "限时任务.异彩斑斓签到") == pytest.approx(15.0)
    assert s10.count("限时任务.唤醒签到") == pytest.approx(12.0)
    assert SUPPLY["1.1"].count("限时任务.清波将起签到") == pytest.approx(1.0)
    assert SUPPLY["1.1"].count("限时任务.新手特许赠礼") == pytest.approx(10.0)
    assert SUPPLY["1.2"].count("限时任务.作战演练·春雷动,万物生") == pytest.approx(0.2)
    assert s14.count("限时任务.相伴赠礼", "限时任务.踞渊北眺签到", "限时任务.明耀晨星签到"
                     ) == pytest.approx(16.0)
    assert s14.count("限时任务.北行险境签到") == pytest.approx(1.0)   # 1.3 末的预热签到
    # 签到活动 / 作战演练 / 叙事活动按活动档案逐条列出,不再有汇总的「当期凭证」「预热签到」
    assert "当期凭证" not in VersionSupply.CATEGORIES
    assert "预热签到" not in VersionSupply.CATEGORIES
    assert s10.count("集成配额交易") == pytest.approx(15.0)
    assert s14.count("集成配额交易") == pytest.approx(10.0)
    # 条目名 = 「组.名称」,可单独取用 / 剔除;名单按全表校验,没录该项的版本按 0 计
    assert s14.count("常驻任务.主线任务·归途之始") == pytest.approx(0.3)
    assert s14.count("限时任务.丰碑留名·兽犼") == pytest.approx(2.4)
    # 1.0 的公告(4796)不列任务名单:取一图流逐项清单,名称 / 分类 / 数额逐条对解包
    tasks10 = SUPPLY["1.0"].categories["常驻任务"]
    assert isinstance(tasks10, dict) and len(tasks10) == 135
    assert SUPPLY["1.0"].count("常驻任务.主线任务") == pytest.approx(10.35)
    assert SUPPLY["1.0"].count("常驻任务.主线任务·无患之患") == pytest.approx(0.3)  # 公告终点
    assert {"主线任务·四方会议", "主线任务·再度启程", "探索任务·据点建设·基建前站·其一",
            "支线任务·晚安，大树·其一", "委托·探索研发·协议稳定2"} <= set(tasks10)
    assert not {"主线任务·四方会谈", "主线任务·再次启程"} & set(tasks10)  # 一图流的错字
    assert SUPPLY["1.0"].count("常驻任务.委托") == pytest.approx(2.42)   # 蚀像寻遗委托
    assert SUPPLY["1.0"].count("限时任务.丰碑留名·旧创") == pytest.approx(4.8)  # 两系列并一笔
    assert SUPPLY["1.7"].count("限时任务.宏运连连乐") == 0.0
    # 分类前缀(「·」接续)可整体取舍:前缀 = 解包任务页签,委托另记
    assert s14.count("常驻任务.主线任务") == pytest.approx(2.85)
    assert s14.count("常驻任务.探索任务") == pytest.approx(1.15)
    assert s14.count("常驻任务.支线任务") == pytest.approx(0.6)
    assert SUPPLY["1.2"].count("常驻任务.探索任务·同袍·无名") == pytest.approx(0.2)
    assert SUPPLY["1.7"].count("常驻任务.探索任务·重建家园·其一") == pytest.approx(0.1)
    assert SUPPLY["1.6"].count("常驻任务.支线任务·开画大吉") == pytest.approx(0.1)
    assert SUPPLY["1.7"].count("常驻任务.主线任务") == 0.0
    assert s14.count("常驻任务", exclude=("常驻任务.主线任务",)) == pytest.approx(1.75)
    assert s14.count(exclude=("常驻任务.主线任务",)) == pytest.approx(
        s14.total_pulls() - 2.85)
    # 叙事活动 = 干员叙事任务链,按活动档案颗粒度记活动名一笔(列在限时任务);
    # 1.0 的四条按解包补列(原先误记成「干员叙事·狼卫」的行动手册 1.2 抽已移出)
    assert not [k for s in SUPPLY.values() for k in s.items() if "干员叙事" in k]
    assert s10.count("限时任务.离群之狼", "限时任务.燃尽记忆之灰",
                     "限时任务.爱，呐喊和原型机", "限时任务.信使的信"
                     ) == pytest.approx(4.8)
    # 各版本常驻 + 限时之和
    both = {"1.0": 79.6, "1.1": 44.16, "1.2": 46.82, "1.3": 28.88, "1.4": 47.6,
            "1.5": 28.5, "1.6": 36.62, "1.7": 22.45}
    for v, n in both.items():
        assert SUPPLY[v].permanent_pulls() + SUPPLY[v].limited_pulls() == pytest.approx(n)
    # 一图流的「镌宇铭星·留影 2.8」按解包拆成拍照 + 联动签到,合计不变
    assert SUPPLY["1.2"].count("限时任务.镌宇铭星·留影", "限时任务.镌宇铭星签到"
                               ) == pytest.approx(2.8)
    # 是不是任务组由录入值的类型决定:任何类别都能录成 {名称: 限定抽}
    s = VersionSupply(days=42, 杂项={"boss首通": 1.0, "简易制作": 0.4})
    assert s.count("杂项") == pytest.approx(1.4)
    assert s.count("杂项.简易制作") == pytest.approx(0.4)


def test_first_versions_itemized() -> None:
    """1.0–1.2 莫氏只有统计表:任务组之外的类别按一图流逐项拆(数值 + 注释),
    四号谷地 / 权限等阶 / 档案采集 / 日常周常 / 通行证都已归入各类,不再留「未分项」。"""
    s = SUPPLY["1.0"]
    # 一图流「地区探索与建设」= 探索(地图 / 醚质 / 模拟空间 / 蚀像刻度与储藏箱)+ 基建;
    # 1.0 另含四号谷地:六图 28.99、醚质 6.45、模拟空间 1.78;建设等级 4.4、据点 1.12
    assert isinstance(s.categories["探索"], dict)      # 1.0–1.2 分项逐项列出,不录总计
    assert s.count("探索") == pytest.approx(68.04)
    assert s.count("探索.四号谷地·枢纽区") == pytest.approx(9.62)
    assert s.count("基建") == pytest.approx(7.84)
    assert s.count("邮件") == pytest.approx(4.9)
    assert s.count("杂项") == pytest.approx(48.02)     # 含权限等阶 9.0 / 档案采集 3.2 等
    assert s.count("杂项.权限等阶奖励") == pytest.approx(9.0)
    assert s.count("日常周常") == pytest.approx(26.6)
    assert s.count("通行证") == pytest.approx(2.778)
    for v, daily, explore, infra, mail, misc in (
            ("1.1", 20.4, 7.0, 1.36, 6.0, 3.5),
            ("1.2", 26.6, 13.67, 2.4, 5.0, 3.91)):
        sv = SUPPLY[v]
        assert sv.count("日常周常") == pytest.approx(daily)
        assert sv.count("通行证") == pytest.approx(2.778)
        assert sv.count("探索", "基建", "邮件", "杂项") == pytest.approx(
            explore + infra + mail + misc)
        assert all(isinstance(sv.categories[c], dict) for c in ("探索", "基建", "邮件", "杂项"))
        assert "未分项" not in sv.categories
    # 版本末预热签到 500 玉(各 1 抽)归下一版,逐条记在限时任务里
    assert SUPPLY["1.1"].count("限时任务.清波将起签到") == pytest.approx(1.0)
    assert SUPPLY["1.2"].count("限时任务.潮起武陵签到") == pytest.approx(1.0)
    assert SUPPLY["1.3"].count("限时任务.寻奇探幽签到") == pytest.approx(1.0)
    assert SUPPLY["1.7"].count("限时任务.蕈属集群签到") == pytest.approx(1.0)
    # 森空岛签到是游戏外资源,莫氏不统计,不入表
    assert not [k for s in SUPPLY.values() for k in s.items() if "森空岛" in k]
    # 1.0–1.2 的当期凭证 = 集成配额交易(5/池) + 签到活动送的 5/池
    for v, quota, signs in (("1.0", 15.0, ("行火留烬签到", "灵动信使签到", "异彩斑斓签到")),
                            ("1.1", 10.0, ("清波静流签到", "狼群瑰宝签到")),
                            ("1.2", 10.0, ("春雷醒物签到", "流光庆时签到"))):
        sv = SUPPLY[v]
        assert sv.count("集成配额交易") == pytest.approx(quota)
        assert sv.count(*(f"限时任务.{n}" for n in signs)) == pytest.approx(quota)
    # 1.3 的「小兽的赠礼」不是任务(隐藏成就),从支线任务挪到杂项
    assert "支线任务·藏剑于谷·小兽的赠礼" not in SUPPLY["1.3"].items()
    lim13 = SUPPLY["1.3"].categories["限时任务"]
    assert isinstance(lim13, dict) and "藏剑于谷·小兽的赠礼" not in lim13
    assert SUPPLY["1.3"].count("杂项") == pytest.approx(1.55)


def test_detail_rows_mix_group_and_plain() -> None:
    """同一类别有的版本录成组、有的只录合计(任务组之外的类别也可以录成 {名称: 抽}):
    明细行只列带「.」的条目,合计行照给。"""
    picked = {"g": {"邮件.更新补偿": 3.9, "邮件.玩家调研问卷": 1.0}, "n": {"邮件": 2.0}}
    rows = _rows(picked, detail=True)
    names = [name for name, _ in rows]
    assert names == ["邮件", "└ 更新补偿", "└ 玩家调研问卷"]
    assert next(c for n, c in rows if n == "邮件") == ["4.9", "2", "6.9"]
    assert not [n for n, _ in _rows(picked) if n.startswith("└")]  # 不带 detail 没有明细


def test_calibers() -> None:
    assert list(VersionSupply.CALIBERS) == [
        "零氪", "大小月卡", "所有", "常驻任务", "限时任务"]
    for s in SUPPLY.values():
        total = s.total_pulls()
        cards = s.count("月卡", "大月卡")
        assert VersionSupply.CALIBERS["所有"](s) == pytest.approx(total)
        assert VersionSupply.CALIBERS["零氪"](s) == pytest.approx(total - cards)
        assert VersionSupply.CALIBERS["大小月卡"](s) == pytest.approx(total)
        assert VersionSupply.CALIBERS["常驻任务"](s) == pytest.approx(s.permanent_pulls())
        assert VersionSupply.CALIBERS["限时任务"](s) == pytest.approx(s.limited_pulls())
        assert s.pass_pulls() - s.f2p_pulls() == pytest.approx(cards)
    # 月卡两类缺省按版本天数 / 协议定制推算
    s16 = SUPPLY["1.6"]
    assert s16.count("月卡") == pytest.approx(41 * MONTHLY_CARD_PER_DAY)
    assert s16.count("大月卡") == pytest.approx(BIG_MONTHLY_CARD)


def test_included_and_picked() -> None:
    s14 = SUPPLY["1.4"]
    tasks = s14.categories["常驻任务"]
    assert isinstance(tasks, dict)
    f2p_items = s14.included("零氪")
    assert not {"月卡", "大月卡"} & f2p_items.keys()
    assert "信用商店" in f2p_items
    assert {"常驻任务.主线任务·归途之始", "限时任务.宏运连连乐",
            "邮件.更新补充", "杂项.干员试用"} <= f2p_items.keys()
    assert sum(f2p_items.values()) == pytest.approx(s14.f2p_pulls())
    assert set(s14.included("常驻任务")) == {f"常驻任务.{k}" for k in tasks}
    assert set(s14.included("所有")) == set(s14.items())
    # 预设口径 + 临时取舍:零氪(含信用商店)− 全部主线任务
    picked = s14.picked("零氪", exclude=("常驻任务.主线任务",))
    assert "信用商店" in picked
    assert not any(k.startswith("常驻任务.主线任务·") for k in picked)
    assert sum(picked.values()) == pytest.approx(s14.f2p_pulls() - 2.85)
    # 只给预设、或只给一侧名单时,另一侧不能把全部条目带进来 / 清空
    assert sum(s14.picked("零氪").values()) == pytest.approx(s14.f2p_pulls())
    assert sum(s14.picked("零氪", exclude=("常驻任务.主线任务",)).values()) == pytest.approx(
        s14.f2p_pulls() - 2.85)
    assert sum(s14.picked("零氪", include=("信用商店",)).values()) == pytest.approx(
        s14.f2p_pulls())
    assert sum(s14.picked(exclude=("月卡",)).values()) == pytest.approx(
        s14.total_pulls() - s14.count("月卡"))
    # 没录该项的版本照常处理(按 0 计)
    assert SUPPLY["1.7"].picked("限时任务")
    assert "限时任务.宏运连连乐" not in SUPPLY["1.7"].picked("限时任务")
    # zeroed:整类 / 「组.名称」置 0(邮件清零,主线·归途之始从常驻任务里扣掉)
    zeroed = s14.zeroed("邮件", "常驻任务.主线任务·归途之始")
    assert zeroed.count("邮件", "常驻任务") == pytest.approx(4.6 - 0.3)
    assert s14.count("邮件") == pytest.approx(6.6)          # 原对象不变


def test_typed_monthly_card_overrides_estimate() -> None:
    """显式传入的月卡数值优先于按天推算;未传的大月卡仍用推算值。"""
    s = VersionSupply(days=42, 月卡=19.78, 常驻任务={"主线任务·归途之始": 2.85})
    assert s.count("月卡") == 19.78
    assert s.count("大月卡") == pytest.approx(BIG_MONTHLY_CARD)
    assert s.total_pulls() == pytest.approx(19.78 + BIG_MONTHLY_CARD + 2.85)
    assert s.f2p_pulls() == pytest.approx(2.85)


def test_rejects_unknown_names() -> None:
    s = SUPPLY["1.4"]
    with pytest.raises(ValueError, match="未登记的类别"):
        s.count("常驻任务.主线任务·归途之始上")
    with pytest.raises(ValueError, match="未登记的类别"):
        VersionSupply(days=42, 信用店=1.0)
    with pytest.raises(ValueError, match="不是任务组"):
        s.zeroed("信用商店.abc")
    with pytest.raises(KeyError):
        s.included("零氪 ")


def _act(name: str, start: str, gems: int | None, **extra) -> dict:
    row = {"id": extra.pop("id", name), "set": "activities", "name": name, "gems": gems,
           "tickets": {}, "time": {"start": start, "end": None}, "panel": "ActivityX",
           "rewardStatus": "overview" if gems is not None else "none", "rewardNote": "无数据"}
    row.update(extra)
    return row


def _mis(mid: str, name: str, gems: int, kind: str = "支线任务", stones: int = 0,
         mission_type: int = 10, **extra) -> dict:
    row = {"id": mid, "name": name, "gems": gems, "tickets": {}, "kind": kind,
           "missionType": mission_type,
           "rewards": [{"id": "item_originium_recharge", "count": stones}] if stones else []}
    row.update(extra)
    return row


def test_mission_group() -> None:
    """分类前缀:解包任务页签 kind;蚀像寻遗委托记「委托」;主线隐藏剧情任务归主线。"""
    assert _mission_group({"id": "e11m2", "kind": "主线任务", "missionType": 0}) == "主线任务"
    assert _mission_group({"id": "f1m32", "kind": "探索任务", "missionType": 2}) == "探索任务"
    assert _mission_group({"id": "db01m2d1", "kind": "其他", "missionType": 8,
                           "delegate": {"type": "重要委托"}}) == "委托"
    assert _mission_group({"id": "e9m3", "kind": "其他", "missionType": 4}) == "主线任务"
    assert _mission_group({"id": "hidden7", "kind": "其他", "missionType": 4}) == "其他"


def test_check_against_unpacked_dataset() -> None:
    """供给表 × 解包数据集:已实锤的逐条核对,给不出的 / 没有的不是 0,也不自动入表。"""
    data = {
        "missions": [_mis("gm02m17", "刀剑无名·其一", 50, "探索任务"),
                     _mis("f1m10", "稼穑不易", 40, "探索任务"),
                     _mis("e11m2", "归途之始", 0, "主线任务", stones=2), _mis("gm02m18", "刀剑无名·其二", 50),
                     _mis("c6m1", "离群之狼", 600), _mis("e2m8", "世代摇篮", 0, "主线任务", stones=2),
                     _mis("gm01m1", "职责所在", 75, "探索任务"),
                     # 蚀像寻遗:引导任务 + 三个版本的同名委托,解包里分不清属于哪一版
                     _mis("db01m1", "蚀像寻遗", 100, "探索任务"), _mis("db01m1d5", "蚀像寻遗", 300, "探索任务"),
                     _mis("db01m1d6", "蚀像寻遗", 300, "探索任务"), _mis("db01m1d7", "蚀像寻遗", 300, "探索任务")],
        "activities": [
            _act("北观禁土", "2026-07-16T07:00+08:00", 1200),
            _act("宏运连连乐", "2026-07-16T07:00+08:00", None, panel="ActivityScratchOffLottery"),
            _act("长耳兽之旅", "2026-04-01T12:00+08:00", None, panel="ActivityWEBFool"),
            _act("战争回响", "2026-07-16T07:00+08:00", None, panel="ActivitySeasonTower"),
            _act("作战演练", "2026-07-16T07:00+08:00", 100, id="trial_1",
                 panel="ActivityCharacterTrial", timeId="time_special_1_4_1"),
            _act("作战演练", "2026-08-09T12:00+08:00", 100, id="trial_2",
                 panel="ActivityCharacterTrial", timeId="time_special_1_4_2"),
            _act("清波将起签到", "2026-03-05T12:00+08:00", 500, id="activity_checkin_v1d0_end",
                 panel="ActivityCharSignCommon", tickets={"standard": 2}),
            _act("陵水渡秋签到", "2026-10-01T12:00+08:00", 1500, panel="ActivityCharSignCommon"),
            _act("焕新月卡赠礼", "2026-04-17T07:00+08:00", 6400),
            _act("丰碑留名·旧创", "2026-02-12T12:00+08:00", 2400, panel="ActivityHighDifficulty"),
            _act("没列的活动", "2026-07-20T12:00+08:00", 1600),
            _act("密境行者", "2026-02-24T12:00+08:00", None, panel="ActivityChallengeDungeon",
                 spaceGroups=[{"name": "六方巧境", "dungeons": [
                     {"id": f"d{i}", "firstPass": {"gems": 200, "tickets": {}, "rewards": []}}
                     for i in range(6)]}], rewardNote="仅副本首通"),
            # 1.0 的叙事活动:活动页的总览只剩占位,数额取关联任务链的奖励之和
            _act("离群之狼", "2025-12-09T04:00+08:00", 600, panel="ActivityCharacterGuideLine",
                 missionIds=["c6m1"]),
            _act("燃尽记忆之灰", "2025-12-09T04:00+08:00", 600, panel="ActivityCharacterGuideLine"),
        ],
    }
    rows = {(r["version"], r["leaf"]): r for r in check_rows(data)}
    assert rows["1.4", "限时任务.北观禁土"]["status"] == "一致"
    # 作战演练按池名对 timeId:两期各 100 玉(临渊望北 / 晨星于此闪耀)
    assert rows["1.4", "限时任务.作战演练·临渊望北"]["source"] == pytest.approx(0.2)
    assert rows["1.4", "限时任务.作战演练·晨星于此闪耀"]["status"] == "一致"
    # 版本末预热签到归下一版(解包 500 玉 = 1 抽)
    assert rows["1.1", "限时任务.清波将起签到"]["status"] == "一致"
    assert rows["1.4", "常驻任务.探索任务·刀剑无名·其一"]["status"] == "一致"
    assert rows["1.5", "限时任务.陵水渡秋签到"]["status"] == "一致"
    # 解包数据集有该条目、但给不出可确认的奖励:网页活动、服务器下发
    assert rows["1.4", "限时任务.宏运连连乐"]["status"] == "无数据"
    assert rows["1.1", "限时任务.长耳兽之旅"]["status"] == "无数据"
    # 「密境行者·<空间组>」按空间组副本首通奖励之和核对(6 × 200 玉 = 2.4 抽)
    assert rows["1.4", "限时任务.密境行者·六方巧境"]["status"] == "一致"
    assert rows["1.4", "限时任务.密境行者·六方巧境"]["source"] == pytest.approx(2.4)
    for v in ("1.4", "1.5", "1.6", "1.7"):                                 # 跨版本,拆不开
        assert rows[v, "限时任务.战争回响"]["status"] == "无数据"
    # 主线按奖励里的源石折算(1 源石 = 0.15 抽);一图流记 30 玉的「职责所在」按解包 75 录入
    assert rows["1.4", "常驻任务.主线任务·归途之始"]["status"] == "一致"
    assert rows["1.0", "常驻任务.主线任务·世代摇篮"]["status"] == "一致"
    assert rows["1.0", "常驻任务.探索任务·职责所在"]["status"] == "一致"
    # 「丰碑留名·旧创」按官方名称记一笔(一图流按系列分列两条),对得上解包的 16 个阶段
    assert rows["1.0", "限时任务.丰碑留名·旧创"]["status"] == "一致"
    # 同名任务跨版本各记一笔、解包里分不清版本的:并成一行,按各版之和对解包合计
    shared = rows["1.0+1.1+1.2", "常驻任务.探索任务·蚀像寻遗"]
    assert (shared["table"], shared["source"], shared["status"]) == (2.0, 2.0, "一致")
    assert "各版之和" in shared["note"]
    assert len([k for k in rows if k[1] == "常驻任务.探索任务·蚀像寻遗"]) == 1
    # 快照里没有的旧活动:手工值照常计入
    assert rows["1.0", "限时任务.宏运连连乐"]["status"] == "源未含"
    # 1.0 的叙事活动在限时任务里按活动页对(离群之狼有同名任务,按任务对也一致)
    assert rows["1.0", "限时任务.离群之狼"]["status"] == "一致"
    assert rows["1.0", "限时任务.燃尽记忆之灰"]["status"] == "一致"
    assert rows["1.0", "限时任务.信使的信"]["status"] == "源未含"   # 合成数据里没给
    # 不一致但登记了原因的不算失败
    assert rows["1.2", "限时任务.焕新月卡赠礼"]["status"] == "已说明"
    text, bad = check_report(data)
    assert bad == 0 and "已说明 1" in text and "不一致 0" in text
    assert "合并项" not in text
    # 数据集给的数与表不同、或分类前缀与解包不一致,才算不一致
    wrong = {**data, "missions": [_mis("gm01m1", "职责所在", 30, "探索任务")]}
    _, bad = check_report(wrong)
    assert bad == 1
    wrong_kind = {**data, "missions": [dict(m, kind="支线任务") if m["id"] == "gm01m1" else m
                                       for m in data["missions"]]}
    text_k, bad_k = check_report(wrong_kind)
    assert bad_k == 1 and "分类不符" in text_k
    # 数据集有奖励、表没列的活动 / 任务只提示:已列的(含补「签到」的同名)与窗口外的不列
    assert {e["name"] for e in uncovered_activities(data)} == {"没列的活动"}
    assert uncovered_missions(data) == []
    extra = {**data, "missions": [*data["missions"], _mis("x1", "没列的任务", 100, "探索任务")]}
    assert [m["id"] for m in uncovered_missions(extra)] == ["x1"]
    # 叙事活动链内的任务按活动名覆盖(1.1 的「红骑士」列在常驻任务里,链末任务不按任务名出现)
    chain = {**data, "missions": [*data["missions"],
                                  _mis("c99m9", "链末任务", 600, "支线任务", mission_type=1)],
             "activities": [*data["activities"], _act(
                 "红骑士", "2026-03-29T12:00+08:00", 600,
                 panel="ActivityCharacterGuideLine", missionIds=["c99m9"])]}
    assert uncovered_missions(chain) == []


def test_activity_version_and_trial_pool() -> None:
    """活动归属版本:版本末预热签到(v1dN_end)归下一版;试炼按 timeId 对池名。"""
    assert _activity_version({"id": "activity_checkin_v1d0_end",
                              "time": {"start": "2026-03-05T12:00+08:00"}}) == "1.1"
    assert _activity_version({"id": "activity_checkin_v1d6_end",
                              "time": {"start": "2026-11-19T12:00+08:00"}}) == "1.7"
    assert _activity_version({"id": "x", "time": {"start": "2026-07-16T07:00+08:00"}}) == "1.4"
    assert _trial_pool({"timeId": "time_special_1_4_1"}) == "临渊望北"
    assert _trial_pool({"timeId": "time_special_1_2_1"}) == "春雷动,万物生"
    assert _trial_pool({"timeId": "time_joint_1_2_2"}) == "辉光庆典"
    assert _trial_pool({"timeId": "time_unknown"}) is None
    assert _trial_pool({"timeId": None}) is None


def test_version_windows_and_attribution() -> None:
    assert version_of("2026-07-16T07:00+08:00") == "1.4"
    assert version_of("2026-07-15T18:00+08:00") == "1.3"    # 维护前一刻还算上一版
    assert version_of("2025-12-09T04:00+08:00") == "1.0"    # 开服前的时间按 1.0
    assert version_of("2027-02-01T12:00+08:00") is None
    windows = version_windows()
    assert windows["1.7"][1].isoformat() == "2027-01-06"    # 最新版本 = 开放日 + 表内天数


def test_load_tasks_requires_dataset(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(supply, "TASKS_DIR", tmp_path / "tasks")
    assert supply.load_tasks() is None


def test_real_dataset_matches_table() -> None:
    """已构建 data/tasks 时,顺带对拍真实数据集:无「不一致」、无漏列任务。"""
    data = supply.load_tasks()
    if data is None:
        pytest.skip("data/tasks 未构建(enddata collection tasks)")
    text, bad = check_report(data)
    assert bad == 0, text
    # 有名称的任务应全部已列入;剩下的是解包里无名隐藏任务(0.15 抽,未列入表)
    assert [m["id"] for m in uncovered_missions(data) if m["name"]] == []


def test_gacha_supply_matches_table() -> None:
    assert gacha.VERSION_FREE_PULLS == F2P_TOTAL
    versions = list(F2P_TOTAL)
    assert [gacha.total_free_pulls(v) for v in versions] == [
        264, 360, 472, 552, 663, 741, 839, 907]
    assert [gacha.total_pass_pulls(v) for v in versions] == [
        292, 410, 550, 654, 793, 896, 1018, 1111]
