# 配方 → 机器映射 · 方案视图

- 接入求解平面解:11 条机器配方(速率口径(次/min)口径)
- 口径:需台数 = ceil(Σ占空比 ÷ 并发);不满速按整台全额计功耗/维持/覆盖;气体散布机/热能池 台数为手动输入,足缺只校验不求解

## 机器占用

| 机器 | 并发 | Σ占空比 | 需台数(槽位口径) | 需台数(求解器口径) | 已分配 | 占用 |
|---|---|---|---|---|---|---|
| 精炼炉 | 1 | 320% | 4 | 4 | 0 | 4 |
| 封装机 | 1 | 200% | 2 | 2 | 0 | 2 |
| 粉碎机 | 1 | 2066.7% | 21 | 21 | 0 | 21 |
| 反应池 | 5 | 640% | 2 | 8 | 0 | 2 |
| 扩容反应池 | 8 | 200% | 1 | 2 | 0 | 1 |
| 研磨机 | 1 | 800% | 8 | 8 | 0 | 8 |
| 提纯机 | 1 | 80% | 1 | 1 | 0 | 1 |

## 链上配方明细(11 条)

| 配方 | 描述 | 机器 | 速率 | 占空比 | 原料 | 产物 | 环境 |
|---|---|---|---|---|---|---|---|
| furnance_copper_nugget_1 | 赤铜块生产（液体） | 精炼炉 | ×36/min | 120% | 赤铜矿×1+清水×1 | 赤铜块×1+污水×1 | — |
| furnance_iron_nugget_1 | 蓝铁块生产 | 精炼炉 | ×60/min | 200% | 蓝铁矿×1 | 蓝铁块×1 | — |
| tools_proc_battery_5_1 | 中容武陵电池合成 | 封装机 | ×12/min | 200% | 壤晶×5+致密源石粉末×20 | 中容武陵电池×1 | — |
| grinder_iron_powder_1 | 蓝铁粉末生产 | 粉碎机 | ×60/min | 200% | 蓝铁块×1 | 蓝铁粉末×1 | — |
| grinder_originium_powder_1 | 源石粉末生产 | 粉碎机 | ×480/min | 1600% | 源矿×1 | 源石粉末×1 | — |
| grinder_plant_moss_powder_3_1 | 砂叶粉末生产 | 粉碎机 | ×80/min | 266.7% | 砂叶×1 | 砂叶粉末×3 | — |
| pool_liquid_liquid_xiranite_1 | 液化息壤合成（液体） | 反应池 | ×96/min | 320% | 息壤×1+清水×1 | 液化息壤×1 | — |
| pool_liquid_xiranite_poly_1 | 壤晶废液合成（液体） | 反应池 | ×96/min | 320% | 液化息壤×1+污水×1 | 壤晶废液×1+惰性壤晶废液×1 | — |
| pool_xiranite_poly_2 | 壤晶合成（液体） | 扩容反应池 | ×60/min | 200% | 壤晶废液×2+蓝铁粉末×1 | 壤晶×1+污水×1 | — |
| thickener_originium_enr_powder_1 | 致密源石粉末生产 | 研磨机 | ×240/min | 800% | 源石粉末×2+砂叶粉末×1 | 致密源石粉末×1 | — |
| liquid_purifier_xiranite_poly_1 | 壤晶废液提纯 | 提纯机 | ×24/min | 80% | 惰性壤晶废液×4 | 壤晶废液×1+清水×1 | — |

## 产线图(mermaid)

```mermaid
flowchart LR
  I_item_copper_nugget[["赤铜块 ×36/min"]]
  I_item_copper_ore(["赤铜矿 ×36/min"])
  I_item_iron_ore(["蓝铁矿 ×60/min"])
  I_item_liquid_sewage["污水"]
  I_item_liquid_water(["清水 ×108/min"])
  I_item_liquid_xiranite_poly["壤晶废液"]
  I_item_originium_ore(["源矿 ×480/min"])
  I_item_plant_moss_3(["砂叶 ×80/min"])
  I_item_proc_battery_5[["中容武陵电池 ×12/min"]]
  I_item_xiranite_powder(["息壤 ×96/min"])
  R_furnance_copper_nugget_1["精炼炉·赤铜块生产（液体）<br/>×36/min"]
  R_furnance_iron_nugget_1["精炼炉·蓝铁块生产<br/>×60/min"]
  R_grinder_iron_powder_1["粉碎机·蓝铁粉末生产<br/>×60/min"]
  R_grinder_originium_powder_1["粉碎机·源石粉末生产<br/>×480/min"]
  R_grinder_plant_moss_powder_3_1["粉碎机·砂叶粉末生产<br/>×80/min"]
  R_liquid_purifier_xiranite_poly_1["提纯机·壤晶废液提纯<br/>×24/min"]
  R_pool_liquid_liquid_xiranite_1["反应池·液化息壤合成（液体）<br/>×96/min"]
  R_pool_liquid_xiranite_poly_1["反应池·壤晶废液合成（液体）<br/>×96/min"]
  R_pool_xiranite_poly_2["扩容反应池·壤晶合成（液体）<br/>×60/min"]
  R_thickener_originium_enr_powder_1["研磨机·致密源石粉末生产<br/>×240/min"]
  R_tools_proc_battery_5_1["封装机·中容武陵电池合成<br/>×12/min"]
  I_item_copper_ore -->|"×36"| R_furnance_copper_nugget_1
  I_item_iron_ore -->|"×60"| R_furnance_iron_nugget_1
  I_item_liquid_sewage -->|"×96"| R_pool_liquid_xiranite_poly_1
  I_item_liquid_water -->|"×36"| R_furnance_copper_nugget_1
  I_item_liquid_water -->|"×96"| R_pool_liquid_liquid_xiranite_1
  I_item_liquid_xiranite_poly -->|"×120"| R_pool_xiranite_poly_2
  I_item_originium_ore -->|"×480"| R_grinder_originium_powder_1
  I_item_plant_moss_3 -->|"×80"| R_grinder_plant_moss_powder_3_1
  I_item_xiranite_powder -->|"×96"| R_pool_liquid_liquid_xiranite_1
  R_furnance_copper_nugget_1 -->|"×36"| I_item_copper_nugget
  R_furnance_copper_nugget_1 -->|"×36"| I_item_liquid_sewage
  R_furnance_iron_nugget_1 -->|"×60"| R_grinder_iron_powder_1
  R_grinder_iron_powder_1 -->|"×60"| R_pool_xiranite_poly_2
  R_grinder_originium_powder_1 -->|"×480"| R_thickener_originium_enr_powder_1
  R_grinder_plant_moss_powder_3_1 -->|"×240"| R_thickener_originium_enr_powder_1
  R_liquid_purifier_xiranite_poly_1 -->|"×24"| I_item_liquid_water
  R_liquid_purifier_xiranite_poly_1 -->|"×24"| I_item_liquid_xiranite_poly
  R_pool_liquid_liquid_xiranite_1 -->|"×96"| R_pool_liquid_xiranite_poly_1
  R_pool_liquid_xiranite_poly_1 -->|"×96"| I_item_liquid_xiranite_poly
  R_pool_liquid_xiranite_poly_1 -->|"×96"| R_liquid_purifier_xiranite_poly_1
  R_pool_xiranite_poly_2 -->|"×60"| I_item_liquid_sewage
  R_pool_xiranite_poly_2 -->|"×60"| R_tools_proc_battery_5_1
  R_thickener_originium_enr_powder_1 -->|"×240"| R_tools_proc_battery_5_1
  R_tools_proc_battery_5_1 -->|"×12"| I_item_proc_battery_5
```

## 设施与需求

- 热能池供电 3200 ≥ 需求 815(余量 2385)

消耗侧(燃料/气体,整台全额口径):
- 热能池×1 烧 中容武陵电池 1.5/min 件(供电 3200)

## ⚠ 警告

(无容量警告;供电与环境只警告,不求解)

完整机器清单与全量配方明细见无参模式报告(`poetry run enddata analysis machine`)。