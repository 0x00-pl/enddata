"""采集+初步处理:任务与活动数据集 → data/tasks/ 目录(按类别分子目录)。

来源(rmxlinux/EndfieldData):
    · 任务:Json/MissionRuntimeAsset/<任务id>_meta.json(任务类型 / 重要度 / 接取方式 /
      rewardId)× TextTable(任务名键 <任务id>_name)× RewardTable × ItemTable
      × I18nTextTable_CN × MissionTypeInfoTable(任务页签 missionViewType)
      × WeekRaidDelegateTable(蚀像寻遗委托:类型 / 难度 / 奖励);TextTable 没有
      <任务id>_name 的任务(如委托「像差探索计划Ⅰ」),任务名键在完整任务文件
      Json/MissionRuntimeAsset/<任务id>.json 的 missionName.key
    · 活动:ActivityTable(名称 / 面板 / 标签 / timeId / 奖励总览 rewardId)
      × TimeRangeTable(起止时间)× ActivityTagTable
      × ActivityConditionalMultiStageTable / ActivityVersionGuideStageTable /
      CheckInRewardTable(分阶段奖励)× ActivityConditionalMultiStageCompleteConditionTable
      (阶段的完成条件)× SystemJumpTable(活动页跳转参数里的任务清单)
      × DungeonSeriesTable / DungeonTable(密境行者各空间组的副本奖励)
      × SeasonTowerTable / SeasonTowerGameGroupTable(战争回响的赛季与周)
目录:data/tasks/missions/<任务id>.json、data/tasks/activities/<活动id>.json,
      index.json 为两类 id 清单。
任务条目:名称 / 类型(kind 按任务页签归为 主线任务 / 探索任务 / 支线任务 / 活动任务 /
      其他,以游戏内页签为准——官方版本说明「全新剧情」的归类多数一致,少数不同:
      1.2 同袍 / 重逢故人、1.4 刀剑无名·其一、1.7 重建家园按页签归探索任务,1.6 开画
      大吉归支线任务;missionType 原值另存,其中 1 是干员叙事任务链——官方称「叙事
      活动」,列在支线任务下,带 characterStory;4 是隐藏剧情任务(如主线「准备工作」
      「破阵」),页签归其他但给源石;8 是蚀像寻遗委托,带 delegate)
      + rewards(逐项物品与数量)+ 汇总(gems 嵌晶玉、tickets 各类寻访凭证张数)
      + delegate(蚀像寻遗委托的任务才有:类型 重要 / 研发 / 定向委托、难度、前置)。
      主线任务自身的奖励只有养成材料与衍质源石,嵌晶玉不在任务奖励表里,gems = 0
      不代表没有可抽的资源(源石按 1:75 折玉由下游换算)。
活动条目:名称 / type / 面板 / 标签 + time(起止,UTC+8;closeTime 为空的长期活动
      end = null)+ 奖励三路:overview(奖励总览)、stages(逐阶段:条件 / 奖励 /
      关联任务)、特例面板(spaceGroups 密境行者副本 / seasonTower 战争回响赛季),
      并给出可确认的合计 gems 与 rewardStatus:
        overview = 总览奖励即合计;stages = 各阶段之和;missions = 关联任务链的奖励之和
        (干员叙事:活动页本身就是那条任务链,旧活动的奖励总览只剩占位);
        partial = 表里只有一部分(密境行者仅副本首通、战争回响无开放时间);
        none = 客户端表没有奖励数据(刮刮乐由服务器随活动数据下发、网页活动只有跳转
        链接、奖励经兑换商店发放、旧活动的奖励总览只剩占位)。
**奖励不在客户端表的活动同样保留条目**(rewardStatus = none / partial,gems = null):
数据集表示「源码里有什么」,缺数据不等于没有奖励,下游不得按 0 计。
累计保留:数据源是 --depth 1 快照(无历史可查),过期活动可能被后续版本移除——1.0
春节的「宏运连连乐」在 2026-12-16 的快照里已不存在。每次构建先读回上一版
data/tasks/,本次快照没有的条目原样保留并标 present = false;首次 / 最后一次采到的
快照日期记在 firstSeen / lastSeen。已采到的条目不会因源码更新而丢失(删 data/ 会丢,
见 src/analysis/README.md 的说明)。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from tools import versions
from tools.datasource import info, repo_dir, run_git_in
from tools.tables import DATA_DIR, I18n, dump_dir, i18n_table, load_tables, tablecfg

PRODUCT = "tasks"

REQUIRED_TABLES = [
    "ActivityTable", "TimeRangeTable", "ActivityTagTable", "RewardTable", "ItemTable",
    "I18nTextTable_CN", "TextTable", "MissionTypeInfoTable", "SystemJumpTable",
    "ActivityConditionalMultiStageTable", "ActivityConditionalMultiStageCompleteConditionTable",
    "ActivityVersionGuideStageTable", "CheckInRewardTable",
    "DungeonSeriesTable", "DungeonTable", "SeasonTowerTable", "SeasonTowerGameGroupTable",
    "WeekRaidDelegateTable",
]

MISSION_DIR = "Json/MissionRuntimeAsset"
SETS = ("missions", "activities")

# 任务页签(MissionTypeInfoTable.missionViewType)→ 归类名
MISSION_VIEWS = {0: "主线任务", 1: "探索任务", 2: "支线任务", 3: "活动任务", 4: "其他"}
CHARACTER_STORY_TYPE = 1  # 干员叙事任务链(官方称叙事活动),missionType 原值
CHARACTER_GUIDE_PANEL = "ActivityCharacterGuideLine"  # 该任务链的活动页

GEM_ITEM = "item_diamond"
COND_MISSION = 19  # 条件类型:完成任务(首个参数 = 任务 id)
_TZ = timezone(timedelta(hours=8))
_TIME_FMT = "%Y/%m/%d %H:%M:%S"
_MARKUP = re.compile(r"<[^>]+>")


def _ticket_kind(item_id: str) -> str | None:
    """寻访凭证分类:ten 十连 / limited 当期限定 / standard 基础 / beginner 启程 /
    special 特许;非凭证返回 None。"""
    if "ticketgacha" not in item_id:
        return None
    if item_id.endswith("_ten"):
        return "ten"
    if "_lt_" in item_id:
        return "limited"
    if "standard" in item_id:
        return "standard"
    if "beginner" in item_id:
        return "beginner"
    return "special"


def _reward(rid: str | None, rewards: dict, item_name: dict[str, str]) -> dict | None:
    """rewardId → {rewardId, rewards: [{id, name, count}], gems, tickets: {类别: 张数}}。

    奖励表里没有该 id 返回 None;带随机奖励池的另记 randomRewards = 池内条数(不折算)。
    """
    row = rewards.get(rid or "") or {}
    if not row:
        return None
    items = [{"id": b.get("id"), "name": item_name.get(b.get("id")) or b.get("id"),
              "count": b.get("count", 0)} for b in row.get("itemBundles") or []]
    out: dict[str, Any] = {"rewardId": rid, "rewards": items, "gems": 0, "tickets": {}}
    for it in items:
        if it["id"] == GEM_ITEM:
            out["gems"] += it["count"]
        kind = _ticket_kind(it["id"] or "")
        if kind:
            out["tickets"][kind] = out["tickets"].get(kind, 0) + it["count"]
    if row.get("probItemBundles"):
        out["randomRewards"] = len(row["probItemBundles"])
    return out


def _total(parts: list[dict]) -> dict:
    """若干奖励信息(_reward 的输出)的嵌晶玉 / 凭证合计。"""
    out: dict[str, Any] = {"gems": 0, "tickets": {}}
    for p in parts:
        out["gems"] += p["gems"]
        for k, n in p["tickets"].items():
            out["tickets"][k] = out["tickets"].get(k, 0) + n
    return out


def _placeholder(info: dict | None) -> bool:
    """奖励总览的占位判定:没有物品,或每项数量都不超过 1(如仅 1 嵌晶玉)。"""
    return not info or not info["rewards"] or all(it["count"] <= 1 for it in info["rewards"])


def _time(time_id: str | None, times: dict) -> dict | None:
    """timeId → {start, end(ISO,UTC+8;长期活动 end = null), ranges(源表原值)}。"""
    ranges = (times.get(time_id or "") or {}).get("timeRangeList") or []
    if not ranges:
        return None

    def moment(text: str | None) -> str | None:
        if not text:
            return None
        dt = datetime.strptime(text, _TIME_FMT).replace(tzinfo=_TZ)
        return dt.isoformat(timespec="minutes")

    return {"start": moment(ranges[0].get("openTime")),
            "end": moment(ranges[-1].get("closeTime")), "ranges": ranges}


def _condition_args(cond: dict) -> list[list[str]]:
    """条件的各参数取字符串列表(任务 id / 状态 / 区域等),其余形态的参数略过。"""
    return [p["valueStringList"] for p in cond.get("parameters") or [] if p.get("valueStringList")]


def _jump_missions(jump: dict | None) -> list[str]:
    """活动页跳转参数(SystemJumpTable.phaseArgs 的 JSON)里的任务清单。"""
    try:
        args = json.loads((jump or {}).get("phaseArgs") or "{}")
    except (json.JSONDecodeError, TypeError):
        return []
    ids = args.get("autoSelectList") if isinstance(args, dict) else None
    return [m for m in ids or [] if isinstance(m, str)]


def _as_list(value) -> list:
    return list(value.values() if isinstance(value, dict) else value or [])


def _conditions(value) -> list[dict]:
    """阶段的条件列表:源表有列表、{键: 条件}、单个条件(带 conditionId / conditionType)三种形态。"""
    if isinstance(value, dict):
        return [value] if "conditionId" in value or "conditionType" in value else list(value.values())
    return list(value or [])


def _stages(aid: str, instruction: str | None, raw: dict, t: I18n,
            rewards: dict, item_name: dict[str, str]) -> list[dict]:
    """活动的分阶段奖励:通用多阶段 / 版本指引 / 签到三张表里取第一张有数据的。

    阶段的完成条件在 ActivityConditionalMultiStageCompleteConditionTable(按 stageId);
    conditionType 19 是「完成任务」,其任务 id 汇入 missions。
    """
    complete = raw["ActivityConditionalMultiStageCompleteConditionTable"]
    for table, key in ((raw["ActivityConditionalMultiStageTable"], aid),
                       (raw["ActivityVersionGuideStageTable"], aid),
                       (raw["ActivityVersionGuideStageTable"], instruction),
                       (raw["CheckInRewardTable"], aid)):
        stage_list = (table.get(key) or {}).get("stageList") if key else None
        if not stage_list:
            continue
        out = []
        for st in sorted(_as_list(stage_list), key=lambda s: s.get("sortId") or 0):
            sid = st.get("stageId") or ""
            conds = _conditions(complete.get(sid, {}).get("conditionList")
                                if sid in complete else st.get("conditions"))
            info = _reward(st.get("rewardId"), rewards, item_name)
            row = {"id": sid, "sortId": st.get("sortId"),
                   "name": t(st.get("name")) or None, "desc": t(st.get("desc")) or None,
                   "missions": [], "conditions": []}
            if st.get("day") is not None:  # 签到活动的第几天
                row["day"] = st["day"]
            for c in conds:
                args = _condition_args(c)
                row["conditions"].append({"type": c.get("conditionType"), "args": args,
                                          "count": c.get("progressToCompare")})
                if c.get("conditionType") == COND_MISSION and args:
                    row["missions"].extend(args[0])
            if info:
                row.update(rewardId=info["rewardId"], rewards=info["rewards"],
                           gems=info["gems"], tickets=info["tickets"])
            out.append(row)
        return out
    return []


def _space_groups(raw: dict, t: I18n, rewards: dict, item_name: dict[str, str]) -> list[dict]:
    """密境行者的空间组(DungeonSeriesTable 中副本 id 含 puzzle 的系列)及其副本奖励。"""
    out = []
    series = sorted(raw["DungeonSeriesTable"].items(), key=lambda kv: kv[1].get("sortId") or 0)
    for sid, s in series:
        dungeon_ids = [d for d in s.get("includeDungeonIds") or [] if "puzzle" in d]
        if not dungeon_ids:
            continue
        dungeons = []
        for did in dungeon_ids:
            d = raw["DungeonTable"].get(did) or {}
            row = {"id": did, "name": t(d.get("dungeonName")) or None}
            for field, key in (("firstPassRewardId", "firstPass"), ("extraRewardId", "extra")):
                info = _reward(d.get(field), rewards, item_name)
                if info:
                    row[key] = info
            dungeons.append(row)
        out.append({"id": sid, "name": t(s.get("name")) or None,
                    "sortId": s.get("sortId"), "dungeons": dungeons})
    return out


def _season_tower(raw: dict, t: I18n, rewards: dict, item_name: dict[str, str]) -> dict:
    """战争回响的赛季 × 周(每关的星级奖励合计);开放时间不在客户端表里。"""
    def game_gems(gid: str) -> int:
        found: list[str] = []

        def walk(v) -> None:
            if isinstance(v, dict):
                for k, x in v.items():
                    if k == "rewardId" and x:
                        found.append(x)
                    else:
                        walk(x)
            elif isinstance(v, list):
                for x in v:
                    walk(x)

        walk(raw["SeasonTowerGameGroupTable"].get(gid) or {})
        infos = (_reward(r, rewards, item_name) for r in sorted(set(found)))
        return _total([i for i in infos if i])["gems"]

    towers: list[dict[str, Any]] = []
    for tid, v in sorted(raw["SeasonTowerTable"].items(), key=lambda kv: int(kv[0])):
        weeks = v.get("weeks") or {}
        towers.append({
            "id": int(tid), "name": t(v.get("name")) or None,
            "weeks": [{"week": int(wk),
                       "games": [{"id": g, "gems": game_gems(g)}
                                 for g in weeks[wk].get("includeGameIdList") or []]}
                      for wk in sorted(weeks, key=int)],
        })
    all_games = [g for tw in towers for w in tw["weeks"] for g in w["games"]]
    return {"towers": towers, "weeks": sum(len(tw["weeks"]) for tw in towers),
            "gems": sum(g["gems"] for g in all_games)}


def _activity(aid: str, a: dict, raw: dict, t: I18n, rewards: dict,
              item_name: dict[str, str], mission_rewards: dict[str, dict]) -> dict:
    panel = a.get("panelId") or ""
    instruction = a.get("instructionId") or None
    tags = raw["ActivityTagTable"]
    tag_names = [_MARKUP.sub("", t((tags.get(k) or {}).get("name")) or "")
                 for k in a.get("tagIds") or []]
    entry: dict[str, Any] = {
        "id": aid, "set": "activities", "name": t(a.get("name")),
        "type": a.get("type"), "panel": panel, "instructionId": instruction,
        "tags": [n for n in tag_names if n] or None,
        "sortId": a.get("sortId"), "timeId": a.get("timeId") or None,
        "time": _time(a.get("timeId"), raw["TimeRangeTable"]),
    }
    overview = _reward(a.get("rewardId"), rewards, item_name)
    stages = _stages(aid, instruction, raw, t, rewards, item_name)
    missions: list[str] = list(_jump_missions(raw["SystemJumpTable"].get(a.get("detailJumpId"))))
    for st in stages:
        missions += [m for m in st["missions"] if m not in missions]
    if overview and not _placeholder(overview):
        entry["overview"] = overview
    if stages:
        entry["stages"] = stages
    if missions:
        entry["missionIds"] = missions

    total: dict | None = None
    rewarded = [st for st in stages if "rewardId" in st]
    if "overview" in entry:
        status, total, note = "overview", entry["overview"], None
    elif rewarded:
        status, note = "stages", None
        total = _total(rewarded)
    elif missions and panel == CHARACTER_GUIDE_PANEL:
        # 干员叙事:活动页即任务链,链内任务的奖励之和就是活动所得(旧活动总览只剩占位)
        chain = [mission_rewards[m] for m in missions if m in mission_rewards]
        if chain:
            status, total, note = "missions", _total(chain), None
        else:
            status, note = "none", "关联任务的奖励不在客户端表"
    elif stages:
        status, note = "none", "阶段表里没有奖励配置(奖励经兑换商店等途径发放)"
    elif panel == "ActivitySeasonTower":
        entry["seasonTower"] = _season_tower(raw, t, rewards, item_name)
        status, note = "partial", "各赛季 / 周的开放时间不在客户端表,无法按版本拆分"
    elif panel == "ActivityChallengeDungeon":
        entry["spaceGroups"] = _space_groups(raw, t, rewards, item_name)
        status, note = "partial", "仅空间组的副本奖励;其余奖励(探索 / 宝箱等)不在客户端表"
    elif panel == "ActivityScratchOffLottery":
        status, note = "none", "刮刮乐奖励由服务器随活动数据下发,客户端表无奖励配置"
    elif panel.startswith("ActivityWEB"):
        status, note = "none", "网页活动,客户端表只有跳转链接"
    else:
        status, note = "none", "客户端表无奖励总览与阶段奖励" + (
            "(奖励总览仅为占位)" if overview else "")
    entry["rewardStatus"] = status
    entry["gems"] = total["gems"] if total else None
    entry["tickets"] = total["tickets"] if total else None
    if note:
        entry["rewardNote"] = note
    return entry


def _mission(mid: str, meta: dict, raw: dict, t: I18n,
             rewards: dict, item_name: dict[str, str], name_key: str | None = None) -> dict:
    """任务条目。名字依次取 TextTable 的 <任务id>_name、完整任务文件的 missionName.key
    (name_key)、委托表行的 name;奖励取任务自己的 rewardId,没有时取委托表的。"""
    mtype = meta.get("missionType")
    view = (raw["MissionTypeInfoTable"].get(str(mtype)) or {}).get("missionViewType")
    delegate = raw["WeekRaidDelegateTable"].get(mid) or {}
    texts = raw["TextTable"]
    name = (t(texts.get(f"{mid}_name")) or t(texts.get(name_key))
            or t(delegate.get("name")))
    rid = meta.get("rewardId") or delegate.get("rewardId")
    info = _reward(rid, rewards, item_name)
    entry: dict[str, Any] = {
        "id": mid, "set": "missions", "name": name,
        "missionType": mtype, "viewType": view,
        "kind": MISSION_VIEWS.get(view, "其他") if view is not None else None,
        "importance": meta.get("missionImportance"),
        "rewardId": rid or None,
        "rewards": info["rewards"] if info else [],
        "gems": info["gems"] if info else 0,
        "tickets": info["tickets"] if info else {},
    }
    if meta.get("acceptMode"):
        entry["acceptMode"] = meta["acceptMode"]
    if delegate:
        entry["delegate"] = {
            "type": t(delegate.get("typeDesc")) or None,
            "difficulty": delegate.get("difficulty"),
            "requires": [x for x in (delegate.get("dependentMission"),
                                     delegate.get("dependentQuest")) if x]}
    if mtype == CHARACTER_STORY_TYPE:
        entry["characterStory"] = True
    return entry


def _mission_blobs(meta: bool) -> list[bytes]:
    """Json/MissionRuntimeAsset 下的文件内容:meta = True 读 <任务id>_meta.json,否则读
    完整任务文件。

    只读本地克隆(工作区直读;partial 克隆经 ls-tree + cat-file)。无克隆返回 [] 并提示:
    任务表是目录里的散文件,不是 TableCfg 单表,HTTP 逐表回退不适用。
    """
    cfg = tablecfg()
    repo = cfg["repo"]
    base = repo_dir(repo)
    if not base.is_dir():
        info(f"  本地无 {repo} 克隆,跳过任务条目({MISSION_DIR})")
        return []
    local = base / MISSION_DIR
    if local.is_dir():
        suffix = "_meta.json" if meta else ".json"
        return [p.read_bytes() for p in sorted(local.glob(f"*{suffix}"))
                if meta or not p.name.endswith("_meta.json")]
    # ls-tree 列的是目录内的裸文件名,取内容要拼回目录路径
    code, out = run_git_in(repo, ["ls-tree", "-z", "--name-only", f"HEAD:{MISSION_DIR}"])
    if code != 0:
        info(f"  {MISSION_DIR} 不在数据源里,跳过任务条目")
        return []
    blobs: list[bytes] = []
    for name in (n for n in out.split("\0") if n.endswith(".json") and (
            n.endswith("_meta.json") == meta)):
        code, blob = run_git_in(repo, ["cat-file", "blob", f"HEAD:{MISSION_DIR}/{name}"])
        blobs.append(blob.encode() if code == 0 else b"")
    return blobs


def load_mission_metas() -> dict[str, dict]:
    """Json/MissionRuntimeAsset/*_meta.json → {任务id: meta}。"""
    metas: dict[str, dict] = {}
    for data in _mission_blobs(meta=True):
        try:
            meta = json.loads(data or b"")
        except json.JSONDecodeError:
            continue
        if isinstance(meta, dict) and meta.get("missionId"):
            metas[meta["missionId"]] = meta
    return metas


def load_mission_name_keys() -> dict[str, str]:
    """完整任务文件的 missionName.key → {任务id: TextTable 键}(只收有键的)。"""
    out: dict[str, str] = {}
    for data in _mission_blobs(meta=False):
        try:
            full = json.loads(data or b"")
        except json.JSONDecodeError:
            continue
        key = (full.get("missionName") or {}).get("key") if isinstance(full, dict) else None
        if key and full.get("missionId"):
            out[full["missionId"]] = key
    return out


def build(raw: dict, t: I18n, metas: dict[str, dict] | None = None,
          name_keys: dict[str, str] | None = None) -> list[dict]:
    """原始表 + 任务 meta → 数据集条目列表(任务在前,活动按开始时间排序)。

    metas / name_keys 缺省时从本地克隆读取(测试里传入内存数据,不读 sources/)。
    """
    rewards, items = raw["RewardTable"], raw["ItemTable"]
    item_name = {iid: n for iid, it in items.items() if (n := t(it.get("name")))}
    if metas is None:
        metas = load_mission_metas()
        if name_keys is None:
            name_keys = load_mission_name_keys()
    name_keys = name_keys or {}
    entries = [_mission(mid, m, raw, t, rewards, item_name, name_keys.get(mid))
               for mid, m in sorted(metas.items())]
    mission_rewards = {e["id"]: {"gems": e["gems"], "tickets": e["tickets"]} for e in entries}
    acts = [_activity(aid, a, raw, t, rewards, item_name, mission_rewards)
            for aid, a in raw["ActivityTable"].items()]
    acts.sort(key=lambda e: ((e["time"] or {}).get("start") or "9999", e["id"]))
    return entries + acts


def merge_previous(entries: list[dict], previous: dict[tuple[str, str], dict],
                   seen: str | None) -> list[dict]:
    """累计保留:并回上一版里本次没采到的条目,并维护 firstSeen / lastSeen / present。

    previous = {(set, id): 旧条目};seen = 本次数据源快照的提交日期。
    """
    current = {(e["set"], e["id"]): e for e in entries}
    for e in entries:
        old = previous.get((e["set"], e["id"])) or {}
        e["firstSeen"] = old.get("firstSeen") or seen
        e["lastSeen"] = seen
        e["present"] = True
    kept = []
    for key, old in previous.items():
        if key not in current:
            old["present"] = False
            kept.append(old)
    return entries + kept


def load_previous() -> dict[tuple[str, str], dict]:
    """读回上一版产物(两类条目),目录不存在返回空;损坏的条目文件跳过。"""
    out: dict[tuple[str, str], dict] = {}
    for name in SETS:
        for f in sorted((DATA_DIR / PRODUCT / name).glob("*.json")):
            try:
                row = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(row, dict) and row.get("id"):
                out[(name, row["id"])] = row
    return out


def _snapshot_date() -> str | None:
    """数据源当前快照的提交日期(累计保留的时间戳);读不到返回 None。"""
    cfg = tablecfg()
    head = versions.repo_head({"repo": cfg["repo"], "branch": cfg["branch"]})
    return head["date"] if head["status"] == "ok" else None


def write(payload: list[dict]) -> None:
    """每条一个文件,按类别子目录存放;index.json 是两类 id 清单(含保留的旧条目)。

    累计保留在这里做:先并回上一版产物里本次没采到的条目(单独构建与 collection all
    都经由本函数,行为一致)。
    """
    entries = merge_previous(payload, load_previous(), _snapshot_date())
    retired = sum(1 for e in entries if not e["present"])
    if retired:
        info(f"  保留 {retired} 条本次快照未含的旧条目(present = false)")

    def finalize(_rows: list, rows: list[dict]) -> dict:
        return {name: [e["id"] for e in rows if e["set"] == name] for name in SETS}

    dump_dir(PRODUCT, entries, subdir=lambda e: e["set"], index_map=lambda e: e["id"],
             index_finalize=finalize)


def main(force: bool = False) -> None:
    raw = load_tables(REQUIRED_TABLES, force=force)
    write(build(raw, I18n(raw[i18n_table()])))


if __name__ == "__main__":
    main()
