"""配方求解(z3 求解器)单元测试。

覆盖:数量解析、物品解析与重名消歧、拆解配方排除、散布机 produce_env 合成条目、
基础/分数/多目标求解、环原生求解(种子自持)、优先配方折扣、持有清单、配方
子集构造、byproducts 硬约束、设施维持/环境维持流量、mermaid 链路图(流量
建点+单入单出收缩)、渲染分节、JSON 输出、总览报告、守恒抽样不变量。

求解器只返回平面解(SolveResult:crafts + strict_ok);FlowGraph 由平面解
构造产出链路图,leaves/byproducts/materials 等合计与 outline/mermaid/
summary/to_dict 渲染均出自它;台数/维持金额等求解口径推导为模块函数
(machine_counts),不在渲染类内。

运行:poetry run pytest tests/ -q
"""

from fractions import Fraction

import pytest

from analysis.recipe_calc import (
    KIND_EXTERN,
    KIND_RAW,
    FlowGraph,
    compute,
    load_recipes,
    machine_counts,
    parse_qty,
    produced_ids,
    recipes_by_id,
    resolve_item,
)
from analysis.solvers import SolveRequest
from analysis.solvers.z3 import Z3Solver


def solve_chart(target, qty, **kw):
    """单目标求解便利:SolveRequest 直驱求解器,返回 FlowGraph(渲染层)。"""
    request = SolveRequest(targets={target: Fraction(qty)}, **kw)
    return FlowGraph(recipes_by_id(), request, Z3Solver(load_recipes()).solve(request))


@pytest.fixture(scope="module")
def rbi():
    return recipes_by_id()


# ---------------------------------------------------------------- 数量与解析
def test_parse_qty():
    assert parse_qty("6") == (Fraction(6), False)
    assert parse_qty("1/2") == (Fraction(1, 2), False)
    assert parse_qty("0.5") == (Fraction(1, 2), False)
    assert parse_qty("60/min") == (Fraction(60), True)
    assert parse_qty("30/分钟") == (Fraction(30), True)
    for bad in ("abc", "0", "-1", "1/0", ""):
        with pytest.raises(ValueError):
            parse_qty(bad)


def test_resolve():
    assert resolve_item("item_iron_cmpt") == ("item_iron_cmpt", [])
    # 重名消歧:铁制零件 = 材料 item_iron_cmpt 与系统蓝图 sysbp_*,参与配方图者优先
    assert resolve_item("铁制零件")[0] == "item_iron_cmpt"
    assert resolve_item("灼铜零件")[0] == "item_copper_enr2_cmpt"
    assert resolve_item("蓝铁瓶")[0] == "item_iron_bottle"
    assert resolve_item("不存在的东西") == (None, [])


def test_dismantler_excluded():
    """拆解配方不计入产出集合;仅能由拆解产出的物品(如惰气)视同最初用料。"""
    produced = produced_ids()
    assert "item_gas_inert" not in produced
    non_dismantler_out = {s.id for r in load_recipes()
                          if not r.id.startswith("dismantler_") for s in r.produce_items}
    assert produced == non_dismantler_out


def test_vaporizer_produce_env():
    """散布机合成条目(produce_env 来源):通入气体 ×6/min 产出对应环境;
    无物品产出、不进产出集合,求解不会被选中。"""
    spreaders = [r for r in load_recipes() if r.produce_env]
    assert {r.produce_env: r.require_items[0].id for r in spreaders} == {
        1: "item_gas_inert", 2: "item_gas_water",
        3: "item_gas_acid", 4: "item_gas_xiranite"}
    for r in spreaders:
        assert r.produce_items == () and r.require_machine == "vaporizer_1"
        assert r.machine_name == "气体散布机"
        assert r.require_items[0].count == 6 and r.require_time is None
    res = compute("item_copper_enr2_cmpt", Fraction(6))
    assert not any(rid.startswith("vaporizer_") for rid in res.crafts)


# ---------------------------------------------------------------- 基础求解
def test_basic_chain():
    chart = solve_chart("item_iron_cmpt", 10)
    assert chart.strict_ok
    assert chart.leaves == {("item_iron_ore", KIND_RAW): Fraction(10)}
    assert chart.crafts == {
        "component_iron_cmpt_1": Fraction(10),
        "furnance_iron_nugget_1": Fraction(10),
    }


def test_fractional_qty():
    chart = solve_chart("item_iron_nugget", Fraction(1, 2))
    assert chart.crafts == {"furnance_iron_nugget_1": Fraction(1, 2)}
    assert chart.leaves == {("item_iron_ore", KIND_RAW): Fraction(1, 2)}


def test_seed_loop_native():
    """环原生求解:锦草 ×10 由 种植+采种 自持供给,种子不求外部,
    清水(水泵采集)为唯一外部投入。"""
    chart = solve_chart("item_plant_grass_1", 10)
    assert chart.strict_ok
    assert chart.crafts == {
        "planter_plant_grass_1_1": Fraction(10),
        "seedcollector_plant_grass_1_1": Fraction(10),
    }
    assert chart.leaves == {("item_liquid_water", KIND_EXTERN): Fraction(10)}
    assert chart.byproducts == {} and chart.byproduct_sources == {}


def test_available_stops_production(rbi):
    """持有清单(available):清单物品只耗不产,不再为其安排产出配方。"""
    request = SolveRequest({"item_plant_grass_1": Fraction(10)},
                           available={"item_plant_grass_seed_1"})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert chart.crafts == {"planter_plant_grass_1_1": Fraction(5)}   # 单次产 2
    assert chart.leaves == {
        ("item_plant_grass_seed_1", KIND_EXTERN): Fraction(5),
        ("item_liquid_water", KIND_EXTERN): Fraction(5),
    }


def test_gatherable_water_external(rbi):
    """清水为采集资源:即便存在回收环配方,也按外部投料计,不建回收机。"""
    chart = solve_chart("item_copper_nugget", 1)
    assert chart.crafts == {"furnance_copper_nugget_1": Fraction(1)}
    assert chart.leaves == {
        ("item_copper_ore", KIND_RAW): Fraction(1),
        ("item_liquid_water", KIND_EXTERN): Fraction(1),
    }
    assert chart.byproducts == {"item_liquid_sewage": Fraction(1)}
    assert chart.byproduct_sources == {"item_liquid_sewage": "furnance_copper_nugget_1"}


def test_spaceship_free_recipe():
    """飞船配方无原料:制造步骤成立但零投入。"""
    chart = solve_chart("item_expcard_stage1_low", 5)
    assert chart.leaves == {}
    assert chart.crafts == {"mfg_exp_1_1": Fraction(5)}


# ---------------------------------------------------------------- 优先配方与子集
def test_preferred_discount(rbi):
    """优先配方成本 1/4(软偏好):首选在折扣下胜出并浮现环境需求。"""
    default_req = SolveRequest({"item_xiranite_powder": Fraction(1)})
    default = FlowGraph(rbi, default_req, Z3Solver(load_recipes()).solve(default_req))
    assert "liquid_transmuter_2_solid_xiranite_powder_1" in default.crafts
    assert default.required_envs() == []
    request = SolveRequest({"item_xiranite_powder": Fraction(1)},
                           preferred={"item_xiranite_powder": "xiranite_oven_xiranite_powder_2"})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert "xiranite_oven_xiranite_powder_2" in chart.crafts
    assert chart.required_envs() == [("稳定环境", ["xiranite_oven_xiranite_powder_2"])]
    assert chart.leaves[("item_gas_inert", KIND_RAW)] == Fraction(6)   # 散布机维持


def test_preferred_twin_recipes():
    """完全等价的双胞胎配方(反应池 _1/_2,给定息壤/清水):折扣确定性选中首选。"""
    res = Z3Solver(load_recipes()).solve(
        SolveRequest({"item_liquid_xiranite": Fraction(2)},
                     available={"item_xiranite_powder", "item_liquid_water"},
                     preferred={"item_liquid_xiranite": "pool_liquid_liquid_xiranite_2"}))
    assert set(res.crafts) == {"pool_liquid_liquid_xiranite_2"}


def test_solver_ctor_recipe_subset():
    """构造传入配方子集:求解被限定在子集内(息壤只能走 oven_2 + 碳块)。"""
    subset = [r for r in load_recipes()
              if r.id in ("xiranite_oven_xiranite_powder_2",
                          "furnance_carbon_material_6")]
    res = Z3Solver(subset).solve(SolveRequest({"item_xiranite_powder": Fraction(2)}))
    assert set(res.crafts) == {"xiranite_oven_xiranite_powder_2",
                               "furnance_carbon_material_6"}


# ---------------------------------------------------------------- 速率口径(60/min)
def test_rate_filter_core_60_per_min():
    """分离芯 60/min:材料流量 + 设施维持(息壤气 36 = 30 原料 + 6 维持)。"""
    chart = solve_chart("item_filter_core", 60)
    assert chart.leaves == {
        ("item_liquid_water", KIND_EXTERN): Fraction(60),
        ("item_gas_xiranite", KIND_EXTERN): Fraction(36),
        ("item_copper_ore", KIND_RAW): Fraction(60),
        ("item_gas_inert", KIND_RAW): Fraction(30),
    }
    assert chart.crafts == {
        "furnance_copper_nugget_1": Fraction(60),
        "liquid_transmuter_2_solid_xiranite_powder_1": Fraction(30),
        "shaper_gas_copper_jar_1": Fraction(30),
        "tools_proc_filter_core_2": Fraction(30),
    }
    assert chart.byproducts == {"item_liquid_sewage": Fraction(60)}
    machines = {r.id: m for r, _, m in machine_counts(chart.recipes_by_id, chart.crafts)}
    assert machines["furnance_copper_nugget_1"] == 2        # 60×2s/60
    assert machines["tools_proc_filter_core_2"] == 1        # 30×2s/60
    assert sum(machines.values()) == 5


def test_rate_filter_core_provided(rbi):
    """给定 息壤/清水:目标链只剩 冶炼+塑形+封装,给定物按外部投料计。"""
    request = SolveRequest({"item_filter_core": Fraction(60)},
                           available={"item_xiranite_powder", "item_liquid_water"})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert chart.crafts == {
        "furnance_copper_nugget_1": Fraction(60),
        "shaper_gas_copper_jar_1": Fraction(30),
        "tools_proc_filter_core_2": Fraction(30),
    }
    assert chart.leaves == {
        ("item_copper_ore", KIND_RAW): Fraction(60),
        ("item_gas_inert", KIND_RAW): Fraction(30),
        ("item_liquid_water", KIND_EXTERN): Fraction(60),
        ("item_xiranite_powder", KIND_EXTERN): Fraction(30),
    }


def test_rate_copper_enr2_6_per_min_provided(rbi):
    """灼铜零件 ×6/min,给定 息壤/清水/赤铜块:含设施维持(息壤系气体)
    与双环境需求(提纯机 _2 稳定 + 反应炉酸性)。"""
    request = SolveRequest({"item_copper_enr2_cmpt": Fraction(6)},
                           available={"item_xiranite_powder", "item_liquid_water",
                                      "item_copper_nugget"})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert chart.strict_ok
    assert chart.crafts == {
        "component_copper_enr2_cmpt_1": Fraction(6),
        "gas_reactor_gas_copper_enr2_1": Fraction(30),
        "liquid_purifier_gas_copper_enr_2": Fraction(30),
        "liquid_transmuter_2_gas_gas_copper_1": Fraction(60),
        "liquid_transmuter_2_solid_copper_enr2_1": Fraction(30),
        "shaper_gas_copper_jar_1": Fraction(15),
        "tools_proc_filter_core_2": Fraction(15),
    }
    mats = chart.materials()
    assert mats["item_copper_nugget"] == Fraction(150)     # 气态 120 + 罐 30
    assert mats["item_gas_inert"] == Fraction(21)          # 罐 15 + 稳定环境 6
    assert mats["item_gas_acid"] == Fraction(6)            # 酸性环境维持
    assert mats["item_gas_xiranite"] == Fraction(48)   # 反应炉 30 + 两台固气转化机维持 18
    assert mats["item_xiranite_powder"] == Fraction(15)
    envs = dict(chart.required_envs())
    assert set(envs) == {"稳定环境", "酸性环境"}
    assert envs["稳定环境"] == ["liquid_purifier_gas_copper_enr_2"]
    assert envs["酸性环境"] == ["gas_reactor_gas_copper_enr2_1"]


# ---------------------------------------------------------------- byproducts 硬约束
def test_byproducts_flag(rbi):
    """byproducts=False 为硬约束:给定赤铜块(无冶炼)可行且零副产物;
    不给定时赤铜块只能冶炼(必产污水)→ 不可行。"""
    solver = Z3Solver(load_recipes())
    ok_req = SolveRequest({"item_copper_enr2_cmpt": Fraction(6)},
                          available={"item_xiranite_powder", "item_liquid_water",
                                     "item_copper_nugget"},
                          byproducts=False)
    chart = FlowGraph(rbi, ok_req, solver.solve(ok_req))
    assert chart.strict_ok
    assert chart.byproducts == {} and chart.byproduct_sources == {}
    assert "furnance_copper_nugget_1" not in chart.crafts
    bad = solver.solve(SolveRequest({"item_copper_enr2_cmpt": Fraction(6)}, byproducts=False))
    assert not bad.strict_ok


# ---------------------------------------------------------------- 多目标与守恒
def test_multi_target(rbi):
    """多目标:一张约束网同时满足,原料聚合不重不漏。"""
    request = SolveRequest({"item_filter_core": Fraction(60), "item_iron_cmpt": Fraction(10)})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert chart.strict_ok
    mats = chart.materials()
    assert mats["item_copper_ore"] == Fraction(60)
    assert mats["item_iron_ore"] == Fraction(10)


def test_conservation_sample(rbi):
    """抽样守恒:目标净产 == 需求量;叶子 = 净缺口(含环境维持供气)。"""
    sample = sorted(i for i in produced_ids() if not i.startswith("item_port_"))[::12]
    solver = Z3Solver(load_recipes())
    for t in sample:
        request = SolveRequest({t: Fraction(7)})
        res = solver.solve(request)
        assert res.strict_ok, t
        chart = FlowGraph(rbi, request, res)
        flows = dict(chart.flows)
        for (iid, _kind), total in chart.leaves.items():
            flows[iid] = flows.get(iid, Fraction(0)) - total
        assert flows.get(t, Fraction(0)) == Fraction(7), t


# ---------------------------------------------------------------- 求解器抽象
def test_solver_abstraction(rbi):
    """注册表:z3 为默认且唯一实现;抽象基类不可实例化;compute 等价。"""
    from analysis.solvers import SOLVERS, RecipeSolver, SolveResult
    assert set(SOLVERS) == {"z3"}
    assert issubclass(Z3Solver, RecipeSolver)
    with pytest.raises(TypeError):
        RecipeSolver()
    via_compute = compute("item_filter_core", Fraction(60))
    request = SolveRequest({"item_filter_core": Fraction(60)})
    via_class = Z3Solver(load_recipes()).solve(request)
    assert isinstance(via_class, SolveResult)
    assert via_compute.crafts == via_class.crafts
    assert (FlowGraph(rbi, request, via_compute).leaves
            == FlowGraph(rbi, request, via_class).leaves)


def test_upkeep_full_machine():
    """不满载也按整台全额计维持:分离芯 30/min 固气转化机占用 0.5 台,
    息壤气 = 15 原料 + 6 维持(线性口径为 3);设备折算与流量口径一致。"""
    chart = solve_chart("item_filter_core", 30)
    assert chart.crafts["liquid_transmuter_2_solid_xiranite_powder_1"] == Fraction(15)
    assert chart.leaves[("item_gas_xiranite", KIND_EXTERN)] == Fraction(21)
    machines = {r.id: m for r, _, m in machine_counts(chart.recipes_by_id, chart.crafts)}
    assert machines["liquid_transmuter_2_solid_xiranite_powder_1"] == 1


# ---------------------------------------------------------------- 最大化 / 供给范围 / 使用量限制
def test_available_external_supply(rbi):
    """available 为无数量清单:列入的可制造物品按外部投料计——只剩最终封装步骤。"""
    request = SolveRequest({"item_filter_core": Fraction(60)},
                           available={"item_copper_jar", "item_xiranite_powder"})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert chart.crafts == {"tools_proc_filter_core_2": Fraction(30)}
    assert chart.leaves == {
        ("item_copper_jar", KIND_EXTERN): Fraction(30),
        ("item_xiranite_powder", KIND_EXTERN): Fraction(30),
    }


def test_maximize_lexicographic(rbi):
    """maximize 为字典序第二目标:成本最优不变,副产物盈余保留;
    无关物品的 maximization 与 available 外部供给叠加时均不为盈余增加制造次数。"""
    request = SolveRequest({"item_filter_core": Fraction(60)},
                           maximize={"item_liquid_sewage": 1})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert chart.crafts == {
        "furnance_copper_nugget_1": Fraction(60),
        "liquid_transmuter_2_solid_xiranite_powder_1": Fraction(30),
        "shaper_gas_copper_jar_1": Fraction(30),
        "tools_proc_filter_core_2": Fraction(30),
    }
    assert chart.byproducts == {"item_liquid_sewage": Fraction(60)}
    # 无关物品:成本最优优先,不为其额外制造
    res4_req = SolveRequest({"item_iron_cmpt": Fraction(10)},
                            maximize={"item_liquid_sewage": 1})
    res4 = Z3Solver(load_recipes()).solve(res4_req)
    assert res4.crafts == {
        "component_iron_cmpt_1": Fraction(10),
        "furnance_iron_nugget_1": Fraction(10),
    }
    assert FlowGraph(rbi, res4_req, res4).byproducts == {}
    # 可制造物品列入 available 后成本最优(仅封装)优先,不为污水盈余回头冶炼
    res3 = Z3Solver(load_recipes()).solve(
        SolveRequest({"item_filter_core": Fraction(60)},
                     available={"item_copper_jar", "item_xiranite_powder"},
                     maximize={"item_liquid_sewage": 1}))
    assert res3.crafts == {"tools_proc_filter_core_2": Fraction(30)}


def test_usage_limits(rbi):
    """usage_max/usage_min 约束外部使用量(净缺口):宽松上限不影响原方案,
    过紧上限迫使换路,下限迫使过量生产并产生盈余副产物。"""
    targets = {"item_filter_core": Fraction(60)}
    solver = Z3Solver(load_recipes())
    loose = solver.solve(SolveRequest(dict(targets),
                                      usage_max={"item_gas_xiranite": Fraction(40)}))
    assert loose.strict_ok and len(loose.crafts) == 4      # 原方案不变(息壤气 36 ≤ 40)
    tight_req = SolveRequest(dict(targets), usage_max={"item_liquid_water": Fraction(30)})
    tight = solver.solve(tight_req)
    chart_t = FlowGraph(rbi, tight_req, tight)
    assert tight.strict_ok
    assert chart_t.leaves[("item_liquid_water", KIND_EXTERN)] <= Fraction(30)
    floor_req = SolveRequest(dict(targets), usage_min={"item_liquid_water": Fraction(100)})
    floor = solver.solve(floor_req)
    chart_f = FlowGraph(rbi, floor_req, floor)
    assert floor.strict_ok
    assert chart_f.leaves[("item_liquid_water", KIND_EXTERN)] == Fraction(100)
    assert chart_f.byproducts["item_copper_nugget"] == Fraction(10)   # 过量冶炼的铜盈余


def test_usage_max_zero_forces_self_production(rbi):
    """--usage-max 息壤气=0(外部使用量 ≤ 0):息壤气必须自产——中容武陵电池
    12/min 换路为天有洪炉产息壤气,需求列表不再含息壤气。"""
    request = SolveRequest({"item_proc_battery_5": Fraction(12)},
                           usage_max={"item_gas_xiranite": Fraction(0)})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    assert chart.strict_ok
    assert not any(iid == "item_gas_xiranite" for iid, _k in chart.leaves)
    assert any(rid.startswith("xiranite_oven_") for rid in chart.crafts)


def test_resolve_usage_max():
    """--usage-max 解析:中文名解析、非负校验;坏输入 SystemExit 列候选。"""
    from analysis.recipe_calc import _resolve_usage_max
    assert _resolve_usage_max(["息壤气=0"]) == {"item_gas_xiranite": Fraction(0)}
    assert _resolve_usage_max(None) == {}
    for bad in ["息壤气", "息壤气=-1", "息壤气=x", "不存在的东西=1"]:
        with pytest.raises(SystemExit):
            _resolve_usage_max([bad])


# ---------------------------------------------------------------- 渲染 / 链路图 / JSON / 报告
def test_mermaid_flow(rbi):
    """链路图:流量建点 + 二部边(副产物同权实线)+ 单入单出收缩。"""
    request = SolveRequest({"item_copper_nugget": Fraction(2)})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    text = chart.mermaid()
    assert text.startswith("flowchart LR")
    assert "I_item_copper_nugget((" in text                  # 目标节点
    assert "I_item_copper_ore([" in text                     # 最初用料(圆角)
    assert "R_furnance_copper_nugget_1" in text
    assert "I_item_liquid_sewage" in text                    # 副产物节点(与产物同权)
    assert "I_item_copper_ore -->|" in text and "-->" in text


def test_mermaid_upkeep_edge(rbi):
    """设施维持边:固气转化机的息壤气 = 原料边 ×30 + 维持边 ×6,源节点标 36。"""
    request = SolveRequest({"item_filter_core": Fraction(60)})
    chart = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request))
    text = chart.mermaid()
    assert 'I_item_gas_xiranite[["息壤气 ×36"]]' in text
    assert '-->|"×30"| R_liquid_transmuter_2_solid_xiranite_powder_1' in text
    assert '-->|"维持 ×6"| R_liquid_transmuter_2_solid_xiranite_powder_1' in text


def test_render_rate_and_batch(rbi):
    rate_req = SolveRequest({"item_filter_core": Fraction(60)})
    chart = FlowGraph(rbi, rate_req, Z3Solver(load_recipes()).solve(rate_req))
    text = chart.summary("分离芯", per_min=True)
    assert "×60/min" in text and "设备需求" in text
    batch_req = SolveRequest({"item_filter_core": Fraction(4)})
    batch = FlowGraph(rbi, batch_req,
                      Z3Solver(load_recipes()).solve(batch_req)).summary("分离芯")
    # 批量模式不含速率数量;describe 的维持*6/min 是设备规格,允许出现
    assert "设备需求" not in batch and "×60/min" not in batch


def test_render_sections(rbi):
    """最终输出分节:目标/需求原料/产出(副产物)/制造步骤/设备/环境/链路图。"""
    request = SolveRequest({"item_copper_enr2_cmpt": Fraction(6)},
                           available={"item_xiranite_powder", "item_liquid_water",
                                      "item_copper_nugget"})
    text = FlowGraph(rbi, request, Z3Solver(load_recipes()).solve(request)).summary(
        "灼铜零件", per_min=True)
    for section in ("目标 灼铜零件", "需求原料", "产出:", "制造步骤",
                    "设备需求", "环境需求", "稳定环境", "酸性环境",
                    "产出链路图", "```mermaid", "flowchart LR"):
        assert section in text, section


def test_to_dict(rbi):
    import json
    request = SolveRequest({"item_filter_core": Fraction(60)})
    res = Z3Solver(load_recipes()).solve(request)
    payload = json.loads(json.dumps(
        FlowGraph(rbi, request, res).to_dict(per_min=True)))
    assert payload["target"]["per_min"] is True
    assert payload["strict_ok"] is True
    kinds = {(leaf["id"], leaf["kind"]) for leaf in payload["leaves"]}
    assert ("item_gas_xiranite", "external") in kinds
    assert ("item_gas_inert", "raw") in kinds
    machines = {m["recipe"]: m["count"] for m in payload["machines"] if "recipe" in m}
    assert machines["tools_proc_filter_core_2"] == 1
    assert payload["mermaid"].startswith("flowchart LR")


def test_build_report_sections():
    from analysis.recipe_calc import build_report
    report = build_report(demos=[("铁制零件", Fraction(10), frozenset())])
    assert "# 配方用料倒推 · 数据概览" in report
    assert "## 示例:铁制零件 ×10" in report
