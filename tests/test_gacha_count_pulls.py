"""gacha_count_pulls 测试:VersionSupply 的录入校验与取舍规则 / 各口径方法之间的关系 /
逐项之和回到来源合计 / 与解包数据集的对拍 / gacha 全勤对照与本表一致。纯数据与算术,
不读 data/(对拍用内存里构造的数据集)。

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
    _rows,
    check_report,
    check_rows,
    uncovered_activities,
    version_of,
    version_windows,
)

# 1.0–1.2 莫氏只有统计表:全部条目(不含月卡)之和应回到「特许可用 + 当期」
SOURCE_TOTAL = {"1.0": 267, "1.1": 96, "1.2": 114}
# 口径「零氪」的逐版本取值(四舍五入);任务与活动的数额经解包数据集逐条核对
F2P_TOTAL = {"1.0": 266, "1.1": 95, "1.2": 113, "1.3": 82, "1.4": 110, "1.5": 78,
             "1.6": 97, "1.7": 67}


def _rounded(pulls: dict[str, float]) -> dict[str, int]:
    return {v: round(n) for v, n in pulls.items()}


def test_table_categories_registered() -> None:
    assert list(SUPPLY) == ["1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7"]
    assert all(set(s.categories) <= set(VersionSupply.CATEGORIES) for s in SUPPLY.values())
    assert [s.days for s in SUPPLY.values()] == [49, 36, 49, 41, 48, 43, 41, 42]


def test_items_sum_back_to_source_total() -> None:
    without_cards = {v: s.count(exclude=("月卡", "大月卡")) for v, s in SUPPLY.items()}
    assert _rounded(dict(list(without_cards.items())[:3])) == SOURCE_TOTAL
    assert _rounded({v: s.f2p_pulls() for v, s in SUPPLY.items()}) == F2P_TOTAL


def test_unsorted_balance_is_explicit() -> None:
    """合计 = 各类相加,没有「给定合计回推余额」的入口;「未分项」是显式数值的过渡项,
    目前只在 1.0–1.3,拆清后这条名单应同步删短。"""
    assert [v for v, s in SUPPLY.items() if s.categories.get("未分项")] == [
        "1.0", "1.1", "1.2", "1.3"]
    rest = {v: s.count(exclude=("未分项", "月卡", "大月卡")) for v, s in SUPPLY.items()}
    for v, total in SOURCE_TOTAL.items():   # 余额 + 其余各类 = 莫氏「特许可用 + 当期」
        assert rest[v] + SUPPLY[v].count("未分项") == pytest.approx(total)


def test_task_groups_use_official_names() -> None:
    s14 = SUPPLY["1.4"]
    tasks = s14.categories["常驻任务"]
    # 常驻任务逐个任务录入:主线 8 + 探索 7 + 支线 7,名称取官方公告
    assert isinstance(tasks, dict) and len(tasks) == 22
    assert set(tasks) >= {
        "主线任务·归途之始", "探索任务·填隙柱地", "支线任务·刀剑无名·一",
        "支线任务·如同流星飞越边界"}
    assert s14.count("限时任务.宏运连连乐", "限时任务.相伴赠礼") == pytest.approx(16.0)
    assert s14.permanent_pulls() == pytest.approx(5.8)
    assert s14.limited_pulls() == pytest.approx(30.8)
    # 条目名 = 「组.名称」,可单独取用 / 剔除;名单按全表校验,没录该项的版本按 0 计
    assert s14.count("常驻任务.主线任务·归途之始") == pytest.approx(0.3)
    assert s14.count("限时任务.丰碑留名·兽犼") == pytest.approx(2.4)
    # 1.0 的公告(4796)不列任务名单:取一图流逐项清单,名称 / 分类 / 数额逐条对解包
    tasks10 = SUPPLY["1.0"].categories["常驻任务"]
    assert isinstance(tasks10, dict) and len(tasks10) == 139
    assert SUPPLY["1.0"].count("常驻任务.主线任务") == pytest.approx(10.35)
    assert SUPPLY["1.0"].count("常驻任务.主线任务·无患之患") == pytest.approx(0.3)  # 公告终点
    assert {"主线任务·四方会议", "主线任务·再度启程", "探索任务·据点建设·基建前站·其一",
            "支线任务·晚安，大树·其一", "探索任务·探索研发·协议稳定2"} <= set(tasks10)
    assert not {"主线任务·四方会谈", "主线任务·再次启程"} & set(tasks10)  # 一图流的错字
    assert SUPPLY["1.0"].count("限时任务.丰碑留名·旧创") == pytest.approx(4.8)  # 两系列并一笔
    assert SUPPLY["1.7"].count("限时任务.宏运连连乐") == 0.0
    # 官方分类前缀(「·」接续)可整体取舍
    assert s14.count("常驻任务.主线任务") == pytest.approx(2.85)
    assert s14.count("常驻任务.探索任务") == pytest.approx(1.05)
    assert s14.count("常驻任务.支线任务") == pytest.approx(1.9)
    assert SUPPLY["1.7"].count("常驻任务.主线任务") == 0.0
    assert s14.count("常驻任务", exclude=("常驻任务.主线任务",)) == pytest.approx(2.95)
    assert s14.count(exclude=("常驻任务.主线任务",)) == pytest.approx(
        s14.total_pulls() - 2.85)
    # 叙事活动 = 干员叙事任务链,只记「支线任务·名称」一笔;1.0 的四条按解包补列
    # (一图流没列,原先误记成「干员叙事·狼卫」的行动手册 1.2 抽已归回未分项)
    assert not [k for s in SUPPLY.values() for k in s.items() if "干员叙事" in k]
    s10 = SUPPLY["1.0"]
    assert s10.count("常驻任务.支线任务·离群之狼", "常驻任务.支线任务·燃尽记忆之灰",
                     "常驻任务.支线任务·爱，呐喊和原型机", "常驻任务.支线任务·信使的信"
                     ) == pytest.approx(4.8)
    # 各版本常驻 + 限时之和
    both = {"1.0": 52.6, "1.1": 23.16, "1.2": 35.82, "1.3": 18.0, "1.4": 36.6,
            "1.5": 22.5, "1.6": 25.62, "1.7": 16.45}
    for v, n in both.items():
        assert SUPPLY[v].permanent_pulls() + SUPPLY[v].limited_pulls() == pytest.approx(n)
    # 一图流的「镌宇铭星·留影 2.8」按解包拆成拍照 + 联动签到,合计不变
    assert SUPPLY["1.2"].count("限时任务.镌宇铭星·留影", "限时任务.镌宇铭星签到"
                               ) == pytest.approx(2.8)
    # 是不是任务组由录入值的类型决定:任何类别都能录成 {名称: 限定抽}
    s = VersionSupply(days=42, 杂项={"boss首通": 1.0, "简易制作": 0.4})
    assert s.count("杂项") == pytest.approx(1.4)
    assert s.count("杂项.简易制作") == pytest.approx(0.4)


def test_first_version_itemized() -> None:
    """1.0 莫氏只有统计表:任务组之外的类别按一图流逐项拆,合计仍回到统计表。"""
    s = SUPPLY["1.0"]
    # 一图流「地区探索与建设」= 莫氏的探索 + 基建;行动手册 / 简制手册 / 兑换码归杂项
    assert s.count("探索") == pytest.approx(30.1)
    assert s.count("基建") == pytest.approx(2.32)
    assert s.count("邮件") == pytest.approx(4.9)
    assert s.count("杂项") == pytest.approx(36.14)
    assert s.count("杂项.行动手册") == pytest.approx(23.57)
    # 森空岛签到是游戏外资源,莫氏不统计,不入表;余额(日常周常 / 通行证 / 四号谷地)显式留着
    assert not [k for k in s.items() if "森空岛" in k]
    named = s.count(exclude=("未分项", "月卡", "大月卡", "当期凭证"))  # 「特许可用」口径
    assert s.count("未分项") == pytest.approx(237 - named)


def test_detail_rows_mix_group_and_plain() -> None:
    """同一类别有的版本录成组、有的只录合计(1.0 的邮件是组,1.3–1.7 是数值):明细行
    只列带「.」的条目,合计行照给。"""
    picked = {"1.0": SUPPLY["1.0"].picked(), "x": VersionSupply(days=1, 邮件=1.0).picked()}
    rows = _rows(picked, detail=True)
    names = [name for name, _ in rows]
    assert "邮件" in names and "└ 更新补偿" in names
    assert "└ 邮件" not in names                                  # 合计值不进明细
    assert next(c for n, c in rows if n == "邮件") == ["4.9", "1", "5.9"]
    assert not [n for n, _ in _rows(picked) if n.startswith("└")]  # 不带 detail 没有明细


def test_calibers() -> None:
    assert list(VersionSupply.CALIBERS) == [
        "零氪", "大小月卡", "零氪+信用商店", "所有", "常驻任务", "限时任务"]
    for s in SUPPLY.values():
        total = s.total_pulls()
        cards, credit = s.count("月卡", "大月卡"), s.count("信用商店")
        assert VersionSupply.CALIBERS["所有"](s) == pytest.approx(total)
        assert VersionSupply.CALIBERS["零氪"](s) == pytest.approx(total - cards - credit)
        assert VersionSupply.CALIBERS["大小月卡"](s) == pytest.approx(total - credit)
        assert VersionSupply.CALIBERS["零氪+信用商店"](s) == pytest.approx(total - cards)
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
    assert not {"月卡", "大月卡", "信用商店"} & f2p_items.keys()
    assert {"常驻任务.主线任务·归途之始", "限时任务.宏运连连乐", "邮件"} <= f2p_items.keys()
    assert sum(f2p_items.values()) == pytest.approx(s14.f2p_pulls())
    assert set(s14.included("常驻任务")) == {f"常驻任务.{k}" for k in tasks}
    assert set(s14.included("所有")) == set(s14.items())
    # 预设口径 + 临时取舍:零氪 + 信用商店 − 全部主线任务
    picked = s14.picked("零氪", include=("信用商店",), exclude=("常驻任务.主线任务",))
    assert "信用商店" in picked
    assert not any(k.startswith("常驻任务.主线任务·") for k in picked)
    assert sum(picked.values()) == pytest.approx(s14.f2p_pulls() + s14.count("信用商店") - 2.85)
    # 只给预设、或只给一侧名单时,另一侧不能把全部条目带进来 / 清空
    assert sum(s14.picked("零氪").values()) == pytest.approx(s14.f2p_pulls())
    assert sum(s14.picked("零氪", exclude=("常驻任务.主线任务",)).values()) == pytest.approx(
        s14.f2p_pulls() - 2.85)
    assert sum(s14.picked("零氪", include=("信用商店",)).values()) == pytest.approx(
        s14.f2p_credit_pulls())
    assert sum(s14.picked(exclude=("月卡",)).values()) == pytest.approx(
        s14.total_pulls() - s14.count("月卡"))
    # 没录该项的版本照常处理(按 0 计)
    assert SUPPLY["1.7"].picked("限时任务")
    assert "限时任务.宏运连连乐" not in SUPPLY["1.7"].picked("限时任务")
    # zeroed:整类 / 「组.名称」置 0(邮件清零,主线·归途之始从常驻任务里扣掉)
    zeroed = s14.zeroed("邮件", "常驻任务.主线任务·归途之始")
    assert zeroed.count("邮件", "常驻任务") == pytest.approx(5.8 - 0.3)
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


def _mis(mid: str, name: str, gems: int, kind: str = "支线任务", stones: int = 0) -> dict:
    return {"id": mid, "name": name, "gems": gems, "tickets": {}, "kind": kind,
            "rewards": [{"id": "item_originium_recharge", "count": stones}] if stones else []}


def test_check_against_unpacked_dataset() -> None:
    """供给表 × 解包数据集:已实锤的逐条核对,给不出的 / 没有的不是 0,也不自动入表。"""
    data = {
        "missions": [_mis("gm02m17", "刀剑无名·其一", 50), _mis("f1m10", "稼穑不易", 40, "探索任务"),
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
            _act("作战演练", "2026-07-16T07:00+08:00", 100, id="trial_1"),
            _act("作战演练", "2026-08-09T12:00+08:00", 100, id="trial_2"),
            _act("陵水渡秋签到", "2026-10-01T12:00+08:00", 1500, panel="ActivityCharSignCommon"),
            _act("焕新月卡赠礼", "2026-04-17T07:00+08:00", 6400),
            _act("丰碑留名·旧创", "2026-02-12T12:00+08:00", 2400, panel="ActivityHighDifficulty"),
            _act("没列的活动", "2026-07-20T12:00+08:00", 1600),
            _act("密境行者", "2026-02-24T12:00+08:00", None, panel="ActivityChallengeDungeon",
                 spaceGroups=[{"name": "六方巧境"}], rewardNote="仅副本首通"),
            # 1.0 的叙事活动:活动页的总览只剩占位,数额取关联任务链的奖励之和
            _act("燃尽记忆之灰", "2025-12-09T04:00+08:00", 600, panel="ActivityCharacterGuideLine"),
        ],
    }
    rows = {(r["version"], r["leaf"]): r for r in check_rows(data)}
    assert rows["1.4", "限时任务.北观禁土"]["status"] == "一致"
    assert rows["1.4", "限时任务.作战演练"]["source"] == pytest.approx(0.4)  # 两期各 100 玉
    assert rows["1.4", "常驻任务.支线任务·刀剑无名·一"]["status"] == "一致"   # 一 = 其一
    assert rows["1.5", "限时任务.陵水渡秋"]["status"] == "一致"              # 名称补「签到」
    # 解包数据集有该条目、但给不出可确认的奖励:网页活动、服务器下发、只有一部分
    assert rows["1.4", "限时任务.宏运连连乐"]["status"] == "无数据"
    assert rows["1.1", "限时任务.长耳兽之旅"]["status"] == "无数据"
    assert rows["1.4", "限时任务.密境行者·六方巧境"]["status"] == "无数据"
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
    # 1.0 的叙事活动:有同名任务的按任务对,其余按活动页对
    assert rows["1.0", "常驻任务.支线任务·离群之狼"]["status"] == "一致"
    assert rows["1.0", "常驻任务.支线任务·燃尽记忆之灰"]["status"] == "一致"
    assert rows["1.0", "常驻任务.支线任务·信使的信"]["status"] == "源未含"   # 合成数据里没给
    # 不一致但登记了原因的不算失败
    assert rows["1.2", "限时任务.焕新月卡赠礼"]["status"] == "已说明"
    text, bad = check_report(data)
    assert bad == 0 and "已说明 1" in text and "不一致 0" in text
    assert "合并项" not in text
    # 数据集给的数与表不同、又没登记原因的,才算不一致
    wrong = {**data, "missions": [_mis("gm01m1", "职责所在", 30, "探索任务")]}
    _, bad = check_report(wrong)
    assert bad == 1
    # 数据集有奖励、表没列的活动只提示:已列的(含补「签到」的同名)与窗口外的不列
    assert {e["name"] for e in uncovered_activities(data)} == {"没列的活动"}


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


def test_gacha_supply_matches_table() -> None:
    assert gacha.VERSION_FREE_PULLS == F2P_TOTAL
    versions = list(F2P_TOTAL)
    assert [gacha.total_free_pulls(v) for v in versions] == [
        266, 361, 474, 556, 666, 744, 841, 908]
    assert [gacha.total_pass_pulls(v) for v in versions] == [
        294, 411, 552, 658, 796, 899, 1020, 1112]
