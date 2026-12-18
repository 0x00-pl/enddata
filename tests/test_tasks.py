"""tasks 采集(collection/tasks.build)单元测试:任务条目(名称 / 归类 / 奖励汇总)、活动条目
(起止时间 / 总览 / 阶段 / 干员叙事任务链 / 无数据状态)、累计保留(merge_previous)。
数据集是内存里的最小原始表,不读 sources/。

运行:poetry run pytest tests/test_tasks.py -q
"""

from __future__ import annotations

from collection import tasks
from collection.tasks import _placeholder, _ticket_kind, build, merge_previous
from tools.tables import I18n

TEXT = {"1": "嵌晶玉", "2": "夺宝奇兵·其一", "3": "北观禁土", "5": "归途之始",
        "6": "红骑士", "7": "像差探索计划Ⅰ"}
ITEMS = {
    "item_diamond": {"name": {"id": 1}},
    "item_ticketgacha_special_single": {"name": {"text": "特许寻访凭证"}},
    "item_ticketgacha_special_single_lt_1_4_1": {"name": {"text": "踞渊北眺寻访凭证"}},
    "item_ticketgacha_special_ten": {"name": {"text": "十连特许寻访凭证"}},
    "item_ticketgacha_standard_single": {"name": {"text": "基础寻访凭证"}},
    "item_trace": {"name": {"text": "存续的痕迹"}},
}
REWARDS = {
    "reward_m_ok": {"itemBundles": [
        {"id": "item_diamond", "count": 50}, {"id": "item_ticketgacha_special_single", "count": 1}]},
    "reward_over": {"itemBundles": [
        {"id": "item_diamond", "count": 1200}, {"id": "item_trace", "count": 7}]},
    "reward_stage": {"itemBundles": [{"id": "item_diamond", "count": 600}]},
    "reward_signin": {"itemBundles": [
        {"id": "item_ticketgacha_special_single_lt_1_4_1", "count": 5},
        {"id": "item_ticketgacha_standard_single", "count": 2},
        {"id": "item_ticketgacha_special_ten", "count": 1}]},
    "reward_placeholder": {"itemBundles": [{"id": "item_diamond", "count": 1}]},
    "reward_delegate": {"itemBundles": [{"id": "item_diamond", "count": 150}]},
}
RAW = {
    "I18nTextTable_CN": TEXT,
    "ItemTable": ITEMS,
    "RewardTable": REWARDS,
    "TextTable": {"e11m2_name": {"id": 5}, "gm02m17_name": {"id": 2},
                  "objective_db01m2_32_001": {"id": 7}},
    "MissionTypeInfoTable": {
        "0": {"missionViewType": 0}, "1": {"missionViewType": 2},
        "2": {"missionViewType": 1}, "8": {"missionViewType": 4}, "10": {"missionViewType": 2}},
    "WeekRaidDelegateTable": {
        # 蚀像寻遗委托:重要委托的名字不在行里(在完整任务文件的 missionName.key)
        "db01m2d1": {"missionId": "db01m2d1", "name": {"id": 0, "text": ""},
                     "rewardId": "reward_delegate", "typeDesc": {"text": "重要委托"},
                     "difficulty": 1, "dependentMission": "", "dependentQuest": "",
                     "weekRaidMissionType": 0},
        "db01m3d2": {"missionId": "db01m3d2", "name": {"text": "探索研发·协议稳定2"},
                     "rewardId": "reward_m_ok", "typeDesc": {"text": "研发委托"},
                     "difficulty": 2, "dependentMission": "e11m2", "dependentQuest": "",
                     "weekRaidMissionType": 3},
    },
    "SystemJumpTable": {"jump_chain": {"phaseArgs": '{"autoSelectList": ["c28m1", "c28m2"]}'}},
    "ActivityTagTable": {"activity_tag_guide": {"name": {"text": "<@x>引入活动</>"}}},
    "ActivityTable": {
        "guide": {"name": {"id": 3}, "panelId": "ActivityVersionGuide", "type": 13,
                  "rewardId": "reward_over", "timeId": "t_new", "tagIds": ["activity_tag_guide"],
                  "instructionId": "instru_guide"},
        "lottery": {"name": {"text": "宏运连连乐"}, "panelId": "ActivityScratchOffLottery",
                    "rewardId": "", "timeId": "t_new"},
        "web": {"name": {"text": "长耳兽之旅"}, "panelId": "ActivityWEBFool", "timeId": "t_new"},
        "chain": {"name": {"id": 6}, "panelId": "ActivityCharacterGuideLine",
                  "rewardId": "reward_placeholder", "timeId": "t_new", "detailJumpId": "jump_chain"},
        "hard": {"name": {"text": "丰碑留名·兽犼"}, "panelId": "ActivityHighDifficulty",
                 "timeId": "t_new"},
        "signin": {"name": {"text": "踞渊北眺签到"}, "panelId": "ActivityCharSignCommon",
                   "timeId": "t_forever"},
        "puzzle": {"name": {"text": "密境行者"}, "panelId": "ActivityChallengeDungeon",
                   "timeId": "t_forever"},
        "tower": {"name": {"text": "战争回响"}, "panelId": "ActivitySeasonTower",
                  "timeId": "t_forever"},
        "shop": {"name": {"text": "集成援助·掌中救星"}, "panelId": "ActivityLimitedFormulaAssistRegion",
                 "timeId": "t_new"},
    },
    "TimeRangeTable": {
        "t_new": {"timeRangeList": [{"openTime": "2026/7/16 7:00:00",
                                     "closeTime": "2026/8/9 12:00:00"}]},
        "t_forever": {"timeRangeList": [{"openTime": "2026/7/16 7:00:00", "closeTime": ""}]},
    },
    "ActivityConditionalMultiStageTable": {
        "hard": {"stageList": {"s1": {"stageId": "s1", "sortId": 1, "rewardId": "reward_stage",
                                      "name": {"text": "首通"}}}},
        "shop": {"stageList": [{"stageId": "shop_1", "sortId": 1,
                                "conditions": {"conditionId": "c", "progressToCompare": 1}}]},
    },
    "ActivityConditionalMultiStageCompleteConditionTable": {
        "s1": {"conditionList": [
            {"conditionType": 19, "progressToCompare": 1,
             "parameters": [{"valueStringList": ["e11m2"]}, {"valueStringList": ["0"]},
                            {"valueStringList": ["3"]}]}]},
    },
    "ActivityVersionGuideStageTable": {},
    "CheckInRewardTable": {
        "signin": {"stageList": [{"stageId": "d1", "sortId": 1, "day": 1,
                                  "rewardId": "reward_signin"}]},
    },
    "DungeonSeriesTable": {
        "dung02_group_puzzle07": {"name": {"text": "六方巧境"}, "sortId": 7,
                                  "includeDungeonIds": ["dung02_puzzle07"]},
        "dung_other": {"name": {"text": "别的副本"}, "sortId": 1, "includeDungeonIds": ["dung_x"]},
    },
    "DungeonTable": {"dung02_puzzle07": {"dungeonName": {"text": "压力感应"},
                                         "firstPassRewardId": "reward_stage"}},
    "SeasonTowerTable": {"1": {"name": {"text": "追忆赛季"},
                               "weeks": {"1": {"includeGameIdList": ["g1"]}}}},
    "SeasonTowerGameGroupTable": {"g1": {"stars": {"3": {"rewardId": "reward_stage"}}}},
}
METAS = {
    "gm02m17": {"missionId": "gm02m17", "missionType": 10, "missionImportance": 1,
                "rewardId": "reward_m_ok", "acceptMode": {"mode": 2, "levelId": "map02_lv008"}},
    "e11m2": {"missionId": "e11m2", "missionType": 0, "missionImportance": 0,
              "rewardId": "reward_placeholder"},
    "c28m2": {"missionId": "c28m2", "missionType": 1, "rewardId": "reward_stage"},
    "db01m2d1": {"missionId": "db01m2d1", "missionType": 8, "missionImportance": 2,
                 "rewardId": ""},
    "db01m3d2": {"missionId": "db01m3d2", "missionType": 8, "missionImportance": 2,
                 "rewardId": ""},
}
NAME_KEYS = {"db01m2d1": "objective_db01m2_32_001"}  # 完整任务文件的 missionName.key


def _entries() -> dict[tuple[str, str], dict]:
    return {(e["set"], e["id"]): e for e in build(RAW, I18n(TEXT), METAS, NAME_KEYS)}


def test_ticket_kind_and_placeholder() -> None:
    assert _ticket_kind("item_diamond") is None
    assert _ticket_kind("item_ticketgacha_special_single") == "special"
    assert _ticket_kind("item_ticketgacha_special_single_lt_1_4_1") == "limited"
    assert _ticket_kind("item_ticketgacha_special_ten") == "ten"
    assert _ticket_kind("item_ticketgacha_standard_single") == "standard"
    assert _placeholder({"rewards": [{"count": 1}]})                 # 只剩 1 玉 = 占位
    assert not _placeholder({"rewards": [{"count": 1}, {"count": 600}]})


def test_mission_entry() -> None:
    e = _entries()
    side = e["missions", "gm02m17"]
    assert side["name"] == "夺宝奇兵·其一"
    assert (side["missionType"], side["kind"]) == (10, "支线任务")
    assert side["gems"] == 50 and side["tickets"] == {"special": 1}
    assert side["rewards"] == [{"id": "item_diamond", "name": "嵌晶玉", "count": 50},
                               {"id": "item_ticketgacha_special_single",
                                "name": "特许寻访凭证", "count": 1}]
    assert side["acceptMode"] == {"mode": 2, "levelId": "map02_lv008"}
    assert "characterStory" not in side
    # 主线任务归「主线任务」;干员叙事任务链(missionType 1)与支线任务同页签,另带标记
    assert (e["missions", "e11m2"]["kind"], e["missions", "e11m2"]["gems"]) == ("主线任务", 1)
    chain = e["missions", "c28m2"]
    assert chain["kind"] == "支线任务" and chain["characterStory"] is True


def test_activity_reward_sources() -> None:
    e = _entries()
    guide = e["activities", "guide"]
    assert guide["name"] == "北观禁土" and guide["tags"] == ["引入活动"]   # 去掉富文本标记
    assert guide["time"] == {"start": "2026-07-16T07:00+08:00",
                             "end": "2026-08-09T12:00+08:00",
                             "ranges": [{"openTime": "2026/7/16 7:00:00",
                                         "closeTime": "2026/8/9 12:00:00"}]}
    assert (guide["rewardStatus"], guide["gems"]) == ("overview", 1200)
    # 阶段奖励 + 完成条件(任务 id 汇入 missions);阶段合计即活动合计
    hard = e["activities", "hard"]
    stage = hard["stages"][0]
    assert (stage["id"], stage["gems"], stage["missions"]) == ("s1", 600, ["e11m2"])
    assert stage["conditions"] == [{"type": 19, "args": [["e11m2"], ["0"], ["3"]], "count": 1}]
    assert (hard["rewardStatus"], hard["gems"]) == ("stages", 600)
    # 凭证按类别计数:当期 / 特许 / 十连(基础凭证不计入限定抽,但原样保留在 tickets 里)
    signin = e["activities", "signin"]
    assert (signin["rewardStatus"], signin["gems"]) == ("stages", 0)
    assert signin["tickets"] == {"limited": 5, "standard": 2, "ten": 1}
    assert signin["stages"][0]["day"] == 1
    assert signin["time"]["end"] is None                           # 长期活动


def test_character_story_chain() -> None:
    """干员叙事:活动页即任务链;旧活动的奖励总览只剩占位,取链内任务奖励之和。"""
    chain = _entries()["activities", "chain"]
    assert chain["name"] == "红骑士"
    assert chain["missionIds"] == ["c28m1", "c28m2"]
    assert (chain["rewardStatus"], chain["gems"]) == ("missions", 600)
    assert "overview" not in chain                                 # 占位的总览不输出


def test_missing_reward_data_is_kept_and_flagged() -> None:
    """奖励不在客户端表的活动照样有条目:gems = None,不是 0。"""
    e = _entries()
    lottery = e["activities", "lottery"]
    assert (lottery["rewardStatus"], lottery["gems"]) == ("none", None)
    assert "服务器" in lottery["rewardNote"]
    assert e["activities", "web"]["rewardNote"].startswith("网页活动")
    shop = e["activities", "shop"]                                 # 阶段表里没有奖励配置
    assert (shop["rewardStatus"], shop["gems"]) == ("none", None)
    puzzle = e["activities", "puzzle"]
    assert (puzzle["rewardStatus"], puzzle["gems"]) == ("partial", None)
    group = puzzle["spaceGroups"][0]
    assert (group["name"], group["dungeons"][0]["firstPass"]["gems"]) == ("六方巧境", 600)
    tower = e["activities", "tower"]
    assert (tower["rewardStatus"], tower["seasonTower"]["gems"]) == ("partial", 600)
    assert tower["seasonTower"]["towers"][0]["weeks"][0]["week"] == 1
    # 活动按开始时间排序输出(同一开始时间再按 id)
    acts = [x for x in build(RAW, I18n(TEXT), METAS) if x["set"] == "activities"]
    assert [a["id"] for a in acts[:3]] == ["chain", "guide", "hard"]


def test_delegate_missions_and_name_fallback() -> None:
    """蚀像寻遗委托:奖励取委托表;名字依次取 <任务id>_name、完整任务文件的
    missionName.key、委托表行。"""
    major = _entries()["missions", "db01m2d1"]   # 重要委托:名字在完整任务文件里
    assert (major["name"], major["gems"], major["rewardId"]) == (
        "像差探索计划Ⅰ", 150, "reward_delegate")
    assert major["kind"] == "其他"               # 委托不在任务页签里,类型另记
    assert major["delegate"] == {"type": "重要委托", "difficulty": 1, "requires": []}
    rd = _entries()["missions", "db01m3d2"]      # 研发委托:名字在委托表行里,前置任务一并记下
    assert (rd["name"], rd["gems"], rd["tickets"]) == ("探索研发·协议稳定2", 50, {"special": 1})
    assert rd["delegate"] == {"type": "研发委托", "difficulty": 2, "requires": ["e11m2"]}
    assert "delegate" not in _entries()["missions", "gm02m17"]   # 不是委托的任务不带
    bare = {(x["set"], x["id"]): x for x in build(RAW, I18n(TEXT), METAS)}
    assert bare["missions", "db01m2d1"]["name"] is None          # 没给任务名键就留空
    assert bare["missions", "db01m3d2"]["name"] == "探索研发·协议稳定2"


def test_build_with_metas_never_reads_sources(monkeypatch) -> None:
    """传了内存数据就不碰本地克隆(测试不依赖 sources/)。"""
    def boom() -> None:
        raise AssertionError("不应读取 sources/")
    monkeypatch.setattr(tasks, "load_mission_metas", boom)
    monkeypatch.setattr(tasks, "load_mission_name_keys", boom)
    built = build(RAW, I18n(TEXT), METAS)
    assert {e["id"] for e in built if e["set"] == "missions"} == set(METAS)


def test_merge_previous_keeps_retired_entries() -> None:
    """累计保留:本次快照没有的旧条目原样并回,present = False;时间戳只前移不回退。"""
    fresh = [{"set": "missions", "id": "m1"}, {"set": "activities", "id": "a1"}]
    previous = {
        ("missions", "m1"): {"set": "missions", "id": "m1", "name": "x",
                             "firstSeen": "2026-10-01", "lastSeen": "2026-11-01",
                             "present": True},
        ("activities", "a0"): {"set": "activities", "id": "a0", "name": "旧活动",
                               "firstSeen": "2026-10-01", "lastSeen": "2026-11-01",
                               "present": True},
    }
    out = {(x["set"], x["id"]): x for x in merge_previous(fresh, previous, "2026-12-16")}
    assert len(out) == 3
    again = out["missions", "m1"]
    assert (again["firstSeen"], again["lastSeen"], again["present"]) == (
        "2026-10-01", "2026-12-16", True)
    new = out["activities", "a1"]
    assert (new["firstSeen"], new["present"]) == ("2026-12-16", True)
    retired = out["activities", "a0"]
    assert (retired["present"], retired["lastSeen"], retired["name"]) == (
        False, "2026-11-01", "旧活动")
