"""RecipeSolver 抽象基类:solve 的输入/输出契约(所有集合以物品 id 为键)。

求解器只依赖配方清单(Iterable[Recipe])与 recipe_calc 的数据层服务
(is_gatherable 等),不经过任何索引对象;求解所需的派生
索引(产出集合、id 直查)由基类从配方清单自行构建。
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field
from fractions import Fraction

from analysis.recipe_calc import (
    RECYCLER_PREFIX,
    Recipe,
    load_recipes,
)


@dataclass(frozen=True)
class SolveRequest:
    """solve 的打包输入:目标产物与求解开关(所有集合以物品 id 为键)。"""

    targets: Mapping[str, Fraction]                 # 目标产物 → 需求量(多目标聚合为一份需求)
    available: Collection[str] = field(default_factory=frozenset)   # 持有/可外部供给清单(只耗不产,不限量)
    preferred: Mapping[str, str] = field(default_factory=dict)      # 物品 → 优先配方 id(软偏好)
    byproducts: bool = True                         # 结果是否计入副产物与维持流量
    maximize: Mapping[str, Fraction] = field(default_factory=dict)   # 最大化净产出:物品 → 权重
    usage_max: Mapping[str, Fraction] = field(default_factory=dict)  # 外部使用量上限:物品 → 量
    usage_min: Mapping[str, Fraction] = field(default_factory=dict)  # 外部使用量下限:物品 → 量


@dataclass(frozen=True)
class SolveResult:
    """solve 的原始输出:整图平面解(精确有理数)。

    crafts    配方 id → 制造次数(仅计入 > 0 的配方);
    strict_ok False = 约束不可满足(crafts 为空,目标无法满足);
    叶子/副产物/环境等展示合计不由求解器给出,由 recipe_calc 的
    FlowGraph 按制造次数推导。
    多目标求解为字典序:minimize 制造次数成本 → maximize 指定物品净产出
      (先保成本最优,再在等价最优解中最大化 maximize 物品的盈余)。
    JSON 序列化(to_json/from_json):跨进程传输用(如 recipe --solve-out
    产出、analysis machine --solve 读回);次数序列化为 "num/den" 精确分数串。
    """

    crafts: Mapping[str, Fraction]
    strict_ok: bool

    def to_json(self) -> str:
        """平面解 → JSON 文本(crafts 按 id 排序;次数为精确分数串)。"""
        return json.dumps(
            {"strict_ok": self.strict_ok,
             "crafts": {rid: str(n) for rid, n in sorted(self.crafts.items())}},
            ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str) -> SolveResult:
        """JSON 文本 → 平面解(to_json 的对偶);结构/数值非法抛 ValueError。"""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"不是合法 JSON:{e}") from e
        if not isinstance(data, dict) or not isinstance(data.get("crafts"), dict):
            raise ValueError("缺少 crafts 对象(应为 SolveResult.to_json 的输出)")
        try:
            crafts = {str(rid): Fraction(str(n)) for rid, n in data["crafts"].items()}
        except (ValueError, ZeroDivisionError) as e:
            raise ValueError(f"crafts 数值不是合法分数:{e}") from e
        return cls(crafts=crafts, strict_ok=bool(data.get("strict_ok")))


class RecipeSolver(ABC):
    """配方求解器抽象基类:在配方清单上对目标物品需求求解,返回平面解。

    构造:
        recipes 参与求解的配方清单(缺省加载全量 data/recipes);
        子集场景(「仅这些配方可用」)直接传入清单。
    派生索引(构造时一次建好):
        recipes_by_id  配方 id → Recipe;
        produced       有产出配方(不含拆解)的物品 id 集合。
    """

    def __init__(self, recipes: Iterable[Recipe] | None = None) -> None:
        self.recipes = load_recipes() if recipes is None else list(recipes)
        self.recipes_by_id = {r.id: r for r in self.recipes}
        self.produced: set[str] = {s.id for r in self.recipes
                                   if not r.id.startswith(RECYCLER_PREFIX)
                                   for s in r.produce_items}

    @abstractmethod
    def solve(self, request: SolveRequest) -> SolveResult:
        """求解目标需求,返回平面解(配方 id → 制造次数 + 可行性)。"""
        raise NotImplementedError
