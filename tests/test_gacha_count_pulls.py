"""gacha_count_pulls 测试:VersionSupply 的录入校验与取舍规则 / 各口径方法之间的关系 /
逐项之和回到来源合计 / gacha 全勤对照与本表一致。纯数据与算术,不读数据集。

运行:poetry run pytest tests/test_gacha_count_pulls.py -q
"""

from __future__ import annotations

import pytest

from analysis import gacha
from analysis.gacha_count_pulls import (
    BIG_MONTHLY_CARD,
    MONTHLY_CARD_PER_DAY,
    SUPPLY,
    VersionSupply,
)

# 主源统计表「特许可用 + 当期」(含信用商店、不含月卡;逐项录入之和应回到这里)
SOURCE_TOTAL = {"1.0": 267, "1.1": 96, "1.2": 114, "1.3": 82, "1.4": 111, "1.5": 78,
                "1.6": 98, "1.7": 68}
# 口径「零氪」= 上者去掉信用商店
F2P_TOTAL = {"1.0": 266, "1.1": 95, "1.2": 113, "1.3": 81, "1.4": 110, "1.5": 77,
             "1.6": 97, "1.7": 67}


def _rounded(pulls: dict[str, float]) -> dict[str, int]:
    return {v: round(n) for v, n in pulls.items()}


def test_table_categories_registered() -> None:
    assert list(SUPPLY) == ["1.0", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7"]
    assert all(set(s.categories) <= set(VersionSupply.CATEGORIES) for s in SUPPLY.values())
    assert [s.days for s in SUPPLY.values()] == [49, 36, 49, 41, 48, 43, 41, 42]


def test_items_sum_back_to_source_total() -> None:
    without_cards = {v: s.count(exclude=("月卡", "大月卡")) for v, s in SUPPLY.items()}
    assert _rounded(without_cards) == SOURCE_TOTAL
    assert _rounded({v: s.f2p_pulls() for v, s in SUPPLY.items()}) == F2P_TOTAL


def test_task_groups() -> None:
    s14 = SUPPLY["1.4"]
    assert s14.categories["常驻任务"] == {"主线": 2.85, "支线": 1.75, "角色任务": 1.2}
    assert s14.categories["限时任务"] == {"活动": 30.4}
    assert s14.permanent_pulls() == pytest.approx(5.8)
    assert s14.limited_pulls() == pytest.approx(30.4)
    # 条目名 = 「组.名称」,可单独取用 / 剔除;名单按全表校验,没录该项的版本按 0 计
    assert s14.count("常驻任务.主线") == pytest.approx(2.85)
    assert SUPPLY["1.0"].count("常驻任务.主线") == 0.0
    assert s14.count("常驻任务", exclude=("常驻任务.主线",)) == pytest.approx(2.95)
    assert s14.count(exclude=("常驻任务.主线",)) == pytest.approx(s14.total_pulls() - 2.85)
    # 各版本常驻 + 限时之和 = 录入的任务四类(主线 / 支线 / 角色任务 / 活动)
    flat = {"1.3": 17.43, "1.4": 36.2, "1.5": 22.3, "1.6": 25.22, "1.7": 16.25}
    for v, n in flat.items():
        assert SUPPLY[v].permanent_pulls() + SUPPLY[v].limited_pulls() == pytest.approx(n)
    # 是不是任务组由录入值的类型决定:任何类别都能录成 {名称: 限定抽}
    s = VersionSupply(days=42, 杂项={"boss首通": 1.0, "简易制作": 0.4})
    assert s.count("杂项") == pytest.approx(1.4)
    assert s.count("杂项.简易制作") == pytest.approx(0.4)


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
    f2p_items = s14.included("零氪")
    assert not {"月卡", "大月卡", "信用商店"} & f2p_items.keys()
    assert {"常驻任务.主线", "限时任务.活动", "邮件"} <= f2p_items.keys()
    assert sum(f2p_items.values()) == pytest.approx(s14.f2p_pulls())
    assert set(s14.included("常驻任务")) == {"常驻任务.主线", "常驻任务.支线", "常驻任务.角色任务"}
    assert set(s14.included("所有")) == set(s14.items())
    # 预设口径 + 临时取舍:零氪 + 信用商店 − 主线
    picked = s14.picked("零氪", include=("信用商店",), exclude=("常驻任务.主线",))
    assert "信用商店" in picked and "常驻任务.主线" not in picked
    assert sum(picked.values()) == pytest.approx(
        s14.f2p_pulls() + s14.count("信用商店") - s14.count("常驻任务.主线"))
    # 只给预设、或只给一侧名单时,另一侧不能把全部条目带进来 / 清空
    assert sum(s14.picked("零氪").values()) == pytest.approx(s14.f2p_pulls())
    assert sum(s14.picked("零氪", exclude=("常驻任务.主线",)).values()) == pytest.approx(
        s14.f2p_pulls() - s14.count("常驻任务.主线"))
    assert sum(s14.picked("零氪", include=("信用商店",)).values()) == pytest.approx(
        s14.f2p_credit_pulls())
    assert sum(s14.picked(exclude=("月卡",)).values()) == pytest.approx(
        s14.total_pulls() - s14.count("月卡"))
    # 没录该项的版本照常处理(按 0 计)
    assert SUPPLY["1.0"].picked("常驻任务") == {}
    # zeroed:整类 / 「组.名称」置 0
    assert s14.zeroed("邮件", "常驻任务.主线").count("邮件", "常驻任务") == pytest.approx(2.95)
    assert s14.count("邮件") == pytest.approx(6.6)          # 原对象不变


def test_typed_monthly_card_overrides_estimate() -> None:
    """显式传入的月卡数值优先于按天推算;未传的大月卡仍用推算值。"""
    s = VersionSupply(days=42, 月卡=19.78, 常驻任务={"主线": 2.85})
    assert s.count("月卡") == 19.78
    assert s.count("大月卡") == pytest.approx(BIG_MONTHLY_CARD)
    assert s.total_pulls() == pytest.approx(19.78 + BIG_MONTHLY_CARD + 2.85)
    assert s.f2p_pulls() == pytest.approx(2.85)


def test_rejects_unknown_names() -> None:
    s = SUPPLY["1.4"]
    with pytest.raises(ValueError, match="未登记的类别"):
        s.count("常驻任务.主线上")
    with pytest.raises(ValueError, match="未登记的类别"):
        VersionSupply(days=42, 信用店=1.0)
    with pytest.raises(ValueError, match="不是任务组"):
        s.zeroed("信用商店.abc")
    with pytest.raises(KeyError):
        s.included("零氪 ")


def test_gacha_supply_matches_table() -> None:
    assert gacha.VERSION_FREE_PULLS == F2P_TOTAL
    versions = list(F2P_TOTAL)
    assert [gacha.total_free_pulls(v) for v in versions] == [
        266, 361, 474, 555, 665, 742, 839, 906]
    assert [gacha.total_pass_pulls(v) for v in versions] == [
        294, 411, 552, 657, 795, 897, 1018, 1110]
