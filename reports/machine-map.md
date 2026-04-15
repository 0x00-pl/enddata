# 配方 → 机器映射 · 机器维度视图

- 机器配方 317 条、机器 18 台;手工 102 条、飞船 8 条(伪设施,见口径)
- 气体环境配方 5 条(稳定环境 4、酸性环境 1);转化机维持气体 2 台(液化息壤、息壤气)
- 机器功耗合计 590(FactoryBuildingTable.powerConsume,与 JamboChen 人工精校逐台一致)
- 供电与环境**只警告不求解**;散布机/热能池台数不做推导,以 --alloc 手动输入为准(一台气体散布机最多覆盖 4 台同环境设备,--mpv 可调)

口径:
- 并发:普通机器 1 配方/台;反应池 5 槽、扩容反应池 8 槽可并发(槽位为玩家口径,源表无字段);不满速沿用求解器口径——功耗/维持/覆盖按整台全额,不按占空比折减
- 手工/飞船无 machineId,归入伪设施列于清单后(飞船 ingredients 恒空 = 定时产出)
- 供电:热能池燃料口径(台数以 --alloc 手动输入,供给 = Σ 燃料 fuel.power × 台数;FactoryPowerStationTable.powerProvide=150 不采用);燃料/环境气体/维持气体计入消耗侧
- 明确不做:电力/环境求解、机器数量上限约束、求解器改动(todo 另行跟踪)

## 机器清单

| 机器 | machineId | 配方数 | 并发 | 环境配方 | 维持 | 功耗 | 产物概览 |
|---|---|---|---|---|---|---|---|
| 灌装机 | filling_powder_mc_1 | 81 | 1 | — | — | 20 | 柑实罐头、紫晶质瓶 等 14 种 |
| 拆解机 | dismantler_1 | 75 | 1 | — | — | 20 | 紫晶质瓶、清水 等 27 种 |
| 精炼炉 | furnance_1 | 28 | 1 | — | — | 5 | 赤铜块、污水 等 16 种 |
| 封装机 | tools_assebling_mc_1 | 18 | 1 | — | — | 20 | 工业爆炸物、低容谷地电池 等 18 种 |
| 粉碎机 | grinder_1 | 12 | 1 | — | — | 5 | 赤铜粉末、蓝铁粉末 等 12 种 |
| 液气转化机 | transmuter_1 | 12 | 1 | — | 液化息壤 6/min | 50 | 水蒸气、清水 等 12 种 |
| 固气转化机 | transmuter_2 | 12 | 1 | — | 息壤气 6/min | 50 | 息壤气、息壤 等 12 种 |
| 塑形机 | shaper_1 | 11 | 1 | — | — | 10 | 赤铜耐压罐、蓝铁瓶 等 11 种 |
| 配件机 | component_mc_1 | 10 | 1 | — | — | 20 | 铁制零件、紫晶零件 等 10 种 |
| 采种机 | seedcollector_1 | 10 | 1 | — | — | 10 | 荞花种子、柑实种子 等 10 种 |
| 反应池 | mix_pool_1 | 8 | 5 槽 | — | — | 50 | 锦草溶液、芽针溶液 等 10 种 |
| 扩容反应池 | mix_pool_2 | 8 | 8 槽 | — | — | 100 | 锦草溶液、芽针溶液 等 10 种 |
| 研磨机 | thickener_1 | 7 | 1 | — | — | 50 | 致密蓝铁粉末、高晶粉末 等 7 种 |
| 装备原件机 | winder_1 | 7 | 1 | — | — | 10 | 紫晶装备原件、蓝铁装备原件 等 7 种 |
| 提纯机 | liquid_purifier_1 | 6 | 1 | 稳定环境 | — | 50 | 重息壤气、壤晶废液 等 6 种 |
| 种植机 | planter_1 | 6 | 1 | — | — | 20 | 锦草、荞花 等 6 种 |
| 天有洪炉 | xiranite_oven_1 | 4 | 1 | 稳定环境 | — | 50 | 息壤、重息壤 等 3 种 |
| 气体反应炉 | gas_reactor_1 | 2 | 1 | 稳定环境、酸性环境 | — | 50 | 气态灼铜、实验息壤铜气 |

## 配方明细

### 灌装机 filling_powder_mc_1 · 81 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| filling_bottled_food_1_1 | 柑实罐头合成 | 柑实罐头×1 | 紫晶质瓶×5+柑实粉末×5 | 10 | — | — |
| filling_bottled_glass_water | 清水（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+清水×1 | 2 | — | — |
| filling_bottled_food_2_1 | 优质柑实罐头合成 | 优质柑实罐头×1 | 蓝铁瓶×10+柑实粉末×10 | 10 | — | — |
| filling_bottled_glass_acid | 沉积酸（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+沉积酸×1 | 2 | — | — |
| filling_bottled_food_3_1 | 精选柑实罐头合成 | 精选柑实罐头×1 | 钢质瓶×10+细磨柑实粉末×10 | 10 | — | — |
| filling_bottled_glass_sewage | 污水（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+污水×1 | 2 | — | — |
| filling_bottled_glass_grass_1 | 锦草溶液（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+锦草溶液×1 | 2 | — | — |
| filling_bottled_glass_grass_2 | 芽针溶液（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+芽针溶液×1 | 2 | — | — |
| filling_bottled_glass_xiranite | 液化息壤（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+液化息壤×1 | 2 | — | — |
| filling_bottled_glass_xiranite_enr | 液化重息壤（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+液化重息壤×1 | 2 | — | — |
| filling_bottled_rec_hp_1_1 | 荞愈胶囊合成 | 荞愈胶囊×1 | 紫晶质瓶×5+荞花粉末×5 | 10 | — | — |
| filling_bottled_glass_xiranite_poly | 壤晶废液（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+壤晶废液×1 | 2 | — | — |
| filling_bottled_rec_hp_2_1 | 优质荞愈胶囊合成 | 优质荞愈胶囊×1 | 蓝铁瓶×10+荞花粉末×10 | 10 | — | — |
| filling_bottled_glass_xiranite_lowpoly | 惰性壤晶废液（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+惰性壤晶废液×1 | 2 | — | — |
| filling_bottled_rec_hp_3_1 | 精选荞愈胶囊合成 | 精选荞愈胶囊×1 | 钢质瓶×10+细磨荞花粉末×10 | 10 | — | — |
| filling_bottled_glass_copper | 赤铜溶液（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+赤铜溶液×1 | 2 | — | — |
| filling_bottled_glass_copper_enr | 赫铜溶液（灌装） | 紫晶质瓶×1 | 紫晶质瓶×1+赫铜溶液×1 | 2 | — | — |
| filling_copperjar_gas_water_1 | 水蒸气（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+水蒸气×1 | 2 | — | — |
| filling_bottled_glassenr_water | 清水（灌装） | 高晶质瓶×1 | 高晶质瓶×1+清水×1 | 2 | — | — |
| filling_copperjar_gas_acid_1 | 酸气（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+酸气×1 | 2 | — | — |
| filling_bottled_glassenr_acid | 沉积酸（灌装） | 高晶质瓶×1 | 高晶质瓶×1+沉积酸×1 | 2 | — | — |
| filling_copperjar_gas_xiranite_1 | 息壤气（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+息壤气×1 | 2 | — | — |
| filling_bottled_glassenr_sewage | 污水（灌装） | 高晶质瓶×1 | 高晶质瓶×1+污水×1 | 2 | — | — |
| filling_copperjar_gas_xiranite_enr_1 | 重息壤气（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+重息壤气×1 | 2 | — | — |
| filling_bottled_glassenr_grass_1 | 锦草溶液（灌装） | 高晶质瓶×1 | 高晶质瓶×1+锦草溶液×1 | 2 | — | — |
| filling_copperjar_gas_inert_1 | 惰气（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+惰气×1 | 2 | — | — |
| filling_bottled_glassenr_grass_2 | 芽针溶液（灌装） | 高晶质瓶×1 | 高晶质瓶×1+芽针溶液×1 | 2 | — | — |
| filling_copperjar_gas_copper_1 | 气态赤铜（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+气态赤铜×1 | 2 | — | — |
| filling_bottled_glassenr_xiranite | 液化息壤（灌装） | 高晶质瓶×1 | 高晶质瓶×1+液化息壤×1 | 2 | — | — |
| filling_copperjar_gas_copper_enr_1 | 气态赫铜（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+气态赫铜×1 | 2 | — | — |
| filling_bottled_glassenr_xiranite_enr | 液化重息壤（灌装） | 高晶质瓶×1 | 高晶质瓶×1+液化重息壤×1 | 2 | — | — |
| filling_bottled_glassenr_xiranite_poly | 壤晶废液（灌装） | 高晶质瓶×1 | 高晶质瓶×1+壤晶废液×1 | 2 | — | — |
| filling_bottled_glassenr_xiranite_lowpoly | 惰性壤晶废液（灌装） | 高晶质瓶×1 | 高晶质瓶×1+惰性壤晶废液×1 | 2 | — | — |
| filling_copperjar_copper_enr2_1 | 气态灼铜（灌装） | 赤铜耐压罐×1 | 赤铜耐压罐×1+气态灼铜×1 | 2 | — | — |
| filling_bottled_glassenr_copper | 赤铜溶液（灌装） | 高晶质瓶×1 | 高晶质瓶×1+赤铜溶液×1 | 2 | — | — |
| filling_bottled_glassenr_copper_enr | 赫铜溶液（灌装） | 高晶质瓶×1 | 高晶质瓶×1+赫铜溶液×1 | 2 | — | — |
| filling_bottled_iron_water | 清水（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+清水×1 | 2 | — | — |
| filling_bottled_iron_acid | 沉积酸（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+沉积酸×1 | 2 | — | — |
| filling_bottled_iron_sewage | 污水（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+污水×1 | 2 | — | — |
| filling_bottled_iron_grass_1 | 锦草溶液（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+锦草溶液×1 | 2 | — | — |
| filling_bottled_iron_grass_2 | 芽针溶液（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+芽针溶液×1 | 2 | — | — |
| filling_bottled_iron_xiranite | 液化息壤（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+液化息壤×1 | 2 | — | — |
| filling_bottled_iron_xiranite_enr | 液化重息壤（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+液化重息壤×1 | 2 | — | — |
| filling_bottled_iron_xiranite_poly | 壤晶废液（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+壤晶废液×1 | 2 | — | — |
| filling_bottled_iron_xiranite_lowpoly | 惰性壤晶废液（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+惰性壤晶废液×1 | 2 | — | — |
| filling_bottled_iron_copper | 赤铜溶液（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+赤铜溶液×1 | 2 | — | — |
| filling_bottled_iron_copper_enr | 赫铜溶液（灌装） | 蓝铁瓶×1 | 蓝铁瓶×1+赫铜溶液×1 | 2 | — | — |
| filling_bottled_ironenr_water | 清水（灌装） | 钢质瓶×1 | 钢质瓶×1+清水×1 | 2 | — | — |
| filling_bottled_ironenr_acid | 沉积酸（灌装） | 钢质瓶×1 | 钢质瓶×1+沉积酸×1 | 2 | — | — |
| filling_bottled_ironenr_sewage | 污水（灌装） | 钢质瓶×1 | 钢质瓶×1+污水×1 | 2 | — | — |
| filling_bottled_ironenr_grass_1 | 锦草溶液（灌装） | 钢质瓶×1 | 钢质瓶×1+锦草溶液×1 | 2 | — | — |
| filling_bottled_ironenr_grass_2 | 芽针溶液（灌装） | 钢质瓶×1 | 钢质瓶×1+芽针溶液×1 | 2 | — | — |
| filling_bottled_ironenr_xiranite | 液化息壤（灌装） | 钢质瓶×1 | 钢质瓶×1+液化息壤×1 | 2 | — | — |
| filling_bottled_ironenr_xiranite_enr | 液化重息壤（灌装） | 钢质瓶×1 | 钢质瓶×1+液化重息壤×1 | 2 | — | — |
| filling_bottled_ironenr_xiranite_poly | 壤晶废液（灌装） | 钢质瓶×1 | 钢质瓶×1+壤晶废液×1 | 2 | — | — |
| filling_bottled_ironenr_xiranite_lowpoly | 惰性壤晶废液（灌装） | 钢质瓶×1 | 钢质瓶×1+惰性壤晶废液×1 | 2 | — | — |
| filling_bottled_ironenr_copper | 赤铜溶液（灌装） | 钢质瓶×1 | 钢质瓶×1+赤铜溶液×1 | 2 | — | — |
| filling_bottled_ironenr_copper_enr | 赫铜溶液（灌装） | 钢质瓶×1 | 钢质瓶×1+赫铜溶液×1 | 2 | — | — |
| filling_bottled_copper_water | 清水（灌装） | 赤铜瓶×1 | 赤铜瓶×1+清水×1 | 2 | — | — |
| filling_bottled_copper_acid | 沉积酸（灌装） | 赤铜瓶×1 | 赤铜瓶×1+沉积酸×1 | 2 | — | — |
| filling_bottled_copper_sewage | 污水（灌装） | 赤铜瓶×1 | 赤铜瓶×1+污水×1 | 2 | — | — |
| filling_bottled_copper_grass_1 | 锦草溶液（灌装） | 赤铜瓶×1 | 赤铜瓶×1+锦草溶液×1 | 2 | — | — |
| filling_bottled_copper_grass_2 | 芽针溶液（灌装） | 赤铜瓶×1 | 赤铜瓶×1+芽针溶液×1 | 2 | — | — |
| filling_bottled_copper_xiranite | 液化息壤（灌装） | 赤铜瓶×1 | 赤铜瓶×1+液化息壤×1 | 2 | — | — |
| filling_bottled_copper_xiranite_enr | 液化重息壤（灌装） | 赤铜瓶×1 | 赤铜瓶×1+液化重息壤×1 | 2 | — | — |
| filling_bottled_copper_xiranite_poly | 壤晶废液（灌装） | 赤铜瓶×1 | 赤铜瓶×1+壤晶废液×1 | 2 | — | — |
| filling_bottled_copper_xiranite_lowpoly | 惰性壤晶废液（灌装） | 赤铜瓶×1 | 赤铜瓶×1+惰性壤晶废液×1 | 2 | — | — |
| filling_bottled_copper_copper | 赤铜溶液（灌装） | 赤铜瓶×1 | 赤铜瓶×1+赤铜溶液×1 | 2 | — | — |
| filling_bottled_copper_copper_enr | 赫铜溶液（灌装） | 赤铜瓶×1 | 赤铜瓶×1+赫铜溶液×1 | 2 | — | — |
| filling_bottled_copperenr_water | 清水（灌装） | 赫铜瓶×1 | 赫铜瓶×1+清水×1 | 2 | — | — |
| filling_bottled_copperenr_acid | 沉积酸（灌装） | 赫铜瓶×1 | 赫铜瓶×1+沉积酸×1 | 2 | — | — |
| filling_bottled_copperenr_sewage | 污水（灌装） | 赫铜瓶×1 | 赫铜瓶×1+污水×1 | 2 | — | — |
| filling_bottled_copperenr_grass_1 | 锦草溶液（灌装） | 赫铜瓶×1 | 赫铜瓶×1+锦草溶液×1 | 2 | — | — |
| filling_bottled_copperenr_grass_2 | 芽针溶液（灌装） | 赫铜瓶×1 | 赫铜瓶×1+芽针溶液×1 | 2 | — | — |
| filling_bottled_copperenr_xiranite | 液化息壤（灌装） | 赫铜瓶×1 | 赫铜瓶×1+液化息壤×1 | 2 | — | — |
| filling_bottled_copperenr_xiranite_enr | 液化重息壤（灌装） | 赫铜瓶×1 | 赫铜瓶×1+液化重息壤×1 | 2 | — | — |
| filling_bottled_copperenr_xiranite_poly | 壤晶废液（灌装） | 赫铜瓶×1 | 赫铜瓶×1+壤晶废液×1 | 2 | — | — |
| filling_bottled_copperenr_xiranite_lowpoly | 惰性壤晶废液（灌装） | 赫铜瓶×1 | 赫铜瓶×1+惰性壤晶废液×1 | 2 | — | — |
| filling_bottled_copperenr_copper | 赤铜溶液（灌装） | 赫铜瓶×1 | 赫铜瓶×1+赤铜溶液×1 | 2 | — | — |
| filling_bottled_copperenr_copper_enr | 赫铜溶液（灌装） | 赫铜瓶×1 | 赫铜瓶×1+赫铜溶液×1 | 2 | — | — |
| filling_bottled_xiranenr_grass_2 | 芽针溶液（灌装） | 实验重息壤瓶×1 | 实验重息壤瓶×1+芽针溶液×5 | 10 | — | — |

### 拆解机 dismantler_1 · 75 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| dismantler_glass_water_1 | 紫晶质瓶生产 | 紫晶质瓶×1+清水×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_acid_1 | 紫晶质瓶生产 | 紫晶质瓶×1+沉积酸×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_sewage_1 | 紫晶质瓶生产 | 紫晶质瓶×1+污水×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_grass_1_1 | 紫晶质瓶生产 | 紫晶质瓶×1+锦草溶液×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_grass_2_1 | 紫晶质瓶生产 | 紫晶质瓶×1+芽针溶液×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_xiranite_1 | 紫晶质瓶生产 | 紫晶质瓶×1+液化息壤×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_xiranite_enr_1 | 紫晶质瓶生产 | 紫晶质瓶×1+液化重息壤×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_xiranite_poly_1 | 紫晶质瓶生产 | 紫晶质瓶×1+壤晶废液×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_xiranite_lowpoly_1 | 紫晶质瓶生产 | 紫晶质瓶×1+惰性壤晶废液×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_glass_copper_1 | 紫晶质瓶生产 | 紫晶质瓶×1+赤铜溶液×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_water_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+水蒸气×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glass_copper_enr_1 | 紫晶质瓶生产 | 紫晶质瓶×1+赫铜溶液×1 | 紫晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_acid_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+酸气×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glassenr_water_1 | 高晶质瓶生产 | 高晶质瓶×1+清水×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_xiranite_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+息壤气×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glassenr_acid_1 | 高晶质瓶生产 | 高晶质瓶×1+沉积酸×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_xiranite_enr_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+重息壤气×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glassenr_sewage_1 | 高晶质瓶生产 | 高晶质瓶×1+污水×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_inert_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+惰气×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glassenr_grass_1_1 | 高晶质瓶生产 | 高晶质瓶×1+锦草溶液×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_copper_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+气态赤铜×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glassenr_grass_2_1 | 高晶质瓶生产 | 高晶质瓶×1+芽针溶液×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_copper_enr_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+气态赫铜×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glassenr_xiranite_1 | 高晶质瓶生产 | 高晶质瓶×1+液化息壤×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_glassenr_xiranite_enr_1 | 高晶质瓶生产 | 高晶质瓶×1+液化重息壤×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_glassenr_xiranite_poly_1 | 高晶质瓶生产 | 高晶质瓶×1+壤晶废液×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_copperjar_gas_copper_enr2_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1+气态灼铜×1 | 赤铜耐压罐×1 | 2 | — | — |
| dismantler_glassenr_xiranite_lowpoly_1 | 高晶质瓶生产 | 高晶质瓶×1+惰性壤晶废液×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_glassenr_copper_1 | 高晶质瓶生产 | 高晶质瓶×1+赤铜溶液×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_glassenr_copper_enr_1 | 高晶质瓶生产 | 高晶质瓶×1+赫铜溶液×1 | 高晶质瓶×1 | 2 | — | — |
| dismantler_iron_water_1 | 蓝铁瓶生产 | 蓝铁瓶×1+清水×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_acid_1 | 蓝铁瓶生产 | 蓝铁瓶×1+沉积酸×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_sewage_1 | 蓝铁瓶生产 | 蓝铁瓶×1+污水×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_grass_1_1 | 蓝铁瓶生产 | 蓝铁瓶×1+锦草溶液×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_grass_2_1 | 蓝铁瓶生产 | 蓝铁瓶×1+芽针溶液×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_xiranite_1 | 蓝铁瓶生产 | 蓝铁瓶×1+液化息壤×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_xiranite_enr_1 | 蓝铁瓶生产 | 蓝铁瓶×1+液化重息壤×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_xiranite_poly_1 | 蓝铁瓶生产 | 蓝铁瓶×1+壤晶废液×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_xiranite_lowpoly_1 | 蓝铁瓶生产 | 蓝铁瓶×1+惰性壤晶废液×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_copper_1 | 蓝铁瓶生产 | 蓝铁瓶×1+赤铜溶液×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_iron_copper_enr_1 | 蓝铁瓶生产 | 蓝铁瓶×1+赫铜溶液×1 | 蓝铁瓶×1 | 2 | — | — |
| dismantler_ironenr_water_1 | 钢质瓶生产 | 钢质瓶×1+清水×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_acid_1 | 钢质瓶生产 | 钢质瓶×1+沉积酸×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_sewage_1 | 钢质瓶生产 | 钢质瓶×1+污水×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_grass_1_1 | 钢质瓶生产 | 钢质瓶×1+锦草溶液×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_grass_2_1 | 钢质瓶生产 | 钢质瓶×1+芽针溶液×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_xiranite_1 | 钢质瓶生产 | 钢质瓶×1+液化息壤×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_xiranite_enr_1 | 钢质瓶生产 | 钢质瓶×1+液化重息壤×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_xiranite_poly_1 | 钢质瓶生产 | 钢质瓶×1+壤晶废液×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_xiranite_lowpoly_1 | 钢质瓶生产 | 钢质瓶×1+惰性壤晶废液×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_copper_1 | 钢质瓶生产 | 钢质瓶×1+赤铜溶液×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_ironenr_copper_enr_1 | 钢质瓶生产 | 钢质瓶×1+赫铜溶液×1 | 钢质瓶×1 | 2 | — | — |
| dismantler_copper_water_1 | 赤铜瓶生产 | 赤铜瓶×1+清水×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_acid_1 | 赤铜瓶生产 | 赤铜瓶×1+沉积酸×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_sewage_1 | 赤铜瓶生产 | 赤铜瓶×1+污水×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_grass_1_1 | 赤铜瓶生产 | 赤铜瓶×1+锦草溶液×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_grass_2_1 | 赤铜瓶生产 | 赤铜瓶×1+芽针溶液×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_xiranite_1 | 赤铜瓶生产 | 赤铜瓶×1+液化息壤×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_xiranite_enr_1 | 赤铜瓶生产 | 赤铜瓶×1+液化重息壤×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_xiranite_poly_1 | 赤铜瓶生产 | 赤铜瓶×1+壤晶废液×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_xiranite_lowpoly_1 | 赤铜瓶生产 | 赤铜瓶×1+惰性壤晶废液×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_copper_1 | 赤铜瓶生产 | 赤铜瓶×1+赤铜溶液×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copper_copper_enr_1 | 赤铜瓶生产 | 赤铜瓶×1+赫铜溶液×1 | 赤铜瓶×1 | 2 | — | — |
| dismantler_copperenr_water_1 | 赫铜瓶生产 | 赫铜瓶×1+清水×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_acid_1 | 赫铜瓶生产 | 赫铜瓶×1+沉积酸×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_sewage_1 | 赫铜瓶生产 | 赫铜瓶×1+污水×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_grass_1_1 | 赫铜瓶生产 | 赫铜瓶×1+锦草溶液×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_grass_2_1 | 赫铜瓶生产 | 赫铜瓶×1+芽针溶液×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_xiranite_1 | 赫铜瓶生产 | 赫铜瓶×1+液化息壤×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_xiranite_enr_1 | 赫铜瓶生产 | 赫铜瓶×1+液化重息壤×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_xiranite_poly_1 | 赫铜瓶生产 | 赫铜瓶×1+壤晶废液×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_xiranite_lowpoly_1 | 赫铜瓶生产 | 赫铜瓶×1+惰性壤晶废液×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_copper_1 | 赫铜瓶生产 | 赫铜瓶×1+赤铜溶液×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_copperenr_copper_enr_1 | 赫铜瓶生产 | 赫铜瓶×1+赫铜溶液×1 | 赫铜瓶×1 | 2 | — | — |
| dismantler_xiranenr_grass_2_1 | 实验重息壤瓶生产 | 实验重息壤瓶×1+芽针溶液×5 | 实验重息壤瓶×1 | 10 | — | — |

### 精炼炉 furnance_1 · 28 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| furnance_copper_nugget_1 | 赤铜块生产（液体） | 赤铜块×1+污水×1 | 赤铜矿×1+清水×1 | 2 | — | — |
| furnance_iron_nugget_1 | 蓝铁块生产 | 蓝铁块×1 | 蓝铁矿×1 | 2 | — | — |
| furnance_iron_nugget_2 | 蓝铁块生产 | 蓝铁块×1 | 蓝铁粉末×1 | 2 | — | — |
| furnance_quartz_glass_1 | 紫晶纤维生产 | 紫晶纤维×1 | 紫晶矿×1 | 2 | — | — |
| furnance_quartz_glass_2 | 紫晶纤维生产 | 紫晶纤维×1 | 紫晶粉末×1 | 2 | — | — |
| furnance_crystal_shell_1 | 晶体外壳生产 | 晶体外壳×1 | 源矿×1 | 2 | — | — |
| furnance_crystal_shell_2 | 晶体外壳生产 | 晶体外壳×1 | 晶体外壳粉末×1 | 2 | — | — |
| furnance_crystal_enr_1 | 密制晶体生产 | 密制晶体×1 | 致密晶体粉末×1 | 2 | — | — |
| furnance_iron_enr_1 | 钢块生产 | 钢块×1 | 致密蓝铁粉末×1 | 2 | — | — |
| furnance_quartz_enr_1 | 高晶纤维生产 | 高晶纤维×1 | 高晶粉末×1 | 2 | — | — |
| furnance_carbon_enr_1 | 稳定碳块生产 | 稳定碳块×1 | 致密碳粉末×1 | 2 | — | — |
| furnance_crystal_enr_powder_1 | 致密晶体粉末生产 | 致密晶体粉末×1 | 致密源石粉末×1 | 2 | — | — |
| furnance_crystal_powder_1 | 晶体外壳粉末生产 | 晶体外壳粉末×1 | 源石粉末×1 | 2 | — | — |
| furnance_carbon_material_6 | 碳块生产 | 碳块×2 | 芽针×1 | 2 | — | — |
| furnance_carbon_material_5 | 碳块生产 | 碳块×2 | 锦草×1 | 2 | — | — |
| furnance_carbon_material_3 | 碳块生产 | 碳块×1 | 砂叶×1 | 2 | — | — |
| furnance_carbon_material_1 | 碳块生产 | 碳块×1 | 荞花×1 | 2 | — | — |
| furnance_carbon_material_2 | 碳块生产 | 碳块×1 | 柑实×1 | 2 | — | — |
| furnance_carbon_material_4 | 碳块生产 | 碳块×1 | 原木×1 | 2 | — | — |
| furnance_carbon_powder_5 | 碳粉末生产 | 碳粉末×2 | 芽针粉末×1 | 2 | — | — |
| furnance_carbon_powder_4 | 碳粉末生产 | 碳粉末×2 | 锦草粉末×1 | 2 | — | — |
| furnance_carbon_powder_3 | 碳粉末生产 | 碳粉末×2 | 砂叶粉末×3 | 2 | — | — |
| furnance_carbon_powder_1 | 碳粉末生产 | 碳粉末×1 | 荞花粉末×1 | 2 | — | — |
| furnance_carbon_powder_2 | 碳粉末生产 | 碳粉末×1 | 柑实粉末×1 | 2 | — | — |
| furnance_carbon_enr_powder_1 | 致密碳粉末生产 | 致密碳粉末×1 | 细磨荞花粉末×1 | 2 | — | — |
| furnance_carbon_enr_powder_2 | 致密碳粉末生产 | 致密碳粉末×1 | 细磨柑实粉末×1 | 2 | — | — |
| furnance_activity_xiranite_nugget_1 | 实验息壤块生产 | 实验息壤块×1 | 息壤×1 | 2 | — | — |
| furnance_activity_xiranite_enr_nugget_1 | 实验重息壤块生产 | 实验重息壤块×1 | 重息壤×1 | 10 | — | — |

### 封装机 tools_assebling_mc_1 · 18 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| tools_proc_bomb_1_1 | 工业爆炸物生产 | 工业爆炸物×1 | 紫晶零件×5+酮化灌木粉末×1 | 10 | — | — |
| tools_proc_battery_1_1 | 低容谷地电池合成 | 低容谷地电池×1 | 紫晶零件×5+源石粉末×10 | 10 | — | — |
| tools_proc_battery_2_1 | 中容谷地电池合成 | 中容谷地电池×1 | 铁制零件×10+源石粉末×15 | 10 | — | — |
| tools_proc_battery_3_1 | 高容谷地电池合成 | 高容谷地电池×1 | 钢制零件×10+致密源石粉末×15 | 10 | — | — |
| tools_proc_rec_hp_4_1 | 芽针针剂合成 | 芽针针剂×1 | 铁制零件×10+蓝铁瓶×5 | 10 | — | — |
| tools_proc_rec_hp_5_1 | 优质芽针针剂合成 | 优质芽针针剂×1 | 赤铜零件×10+赤铜瓶×5 | 10 | — | — |
| tools_proc_food_4_1 | 锦草软饮合成 | 锦草软饮×1 | 铁制零件×10+蓝铁瓶×5 | 10 | — | — |
| tools_proc_food_5_1 | 优质锦草软饮合成 | 优质锦草软饮×1 | 赤铜零件×10+赤铜瓶×5 | 10 | — | — |
| tools_proc_battery_4_1 | 低容武陵电池合成 | 低容武陵电池×1 | 息壤×5+致密源石粉末×15 | 10 | — | — |
| tools_proc_battery_5_1 | 中容武陵电池合成 | 中容武陵电池×1 | 壤晶×5+致密源石粉末×20 | 10 | — | — |
| tools_proc_activity_xiranite_enr_tool_1 | 实验玉铜发散器合成 | 实验玉铜发散器×1 | 实验重息壤零件×1+赫铜块×1 | 10 | — | — |
| tools_proc_activity_xiranite_hulu_1 | 息壤葫芦合成 | 息壤葫芦×1 | 实验息壤瓶×5+实验息壤零件×5 | 10 | — | — |
| tools_proc_activity_xiranite_enr_hulu_1 | 息壤玉葫芦合成 | 息壤玉葫芦×1 | 实验重息壤瓶×1+实验玉铜发散器×1 | 10 | — | — |
| tools_proc_filter_core_2 | 分离芯合成 | 分离芯×2 | 赤铜耐压罐×1+息壤×1 | 2 | — | — |
| tools_proc_activity_xiranite_copper_tool_1 | 实验铜骨骼合成 | 实验铜骨骼×1 | 赤铜零件×4+息壤×1 | 2 | — | — |
| tools_proc_activity_copper_poly_tool_1 | 实验息壤铜骨骼合成 | 实验息壤铜骨骼×1 | 实验息壤铜零件×1+重息壤×1 | 10 | — | — |
| tools_proc_activity_xiranite_lung | 息壤龙泡泡合成 | 息壤龙泡泡×1 | 实验龙泡泡外壳×5+实验铜骨骼×5 | 10 | — | — |
| tools_proc_activity_xiranite_enr_lung | 重息壤龙泡泡合成 | 重息壤龙泡泡×1 | 实验龙泡泡重壳×1+实验息壤铜骨骼×1 | 10 | — | — |

### 粉碎机 grinder_1 · 12 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| grinder_copper_powder_1 | 赤铜粉末生产 | 赤铜粉末×1 | 赤铜块×1 | 2 | — | — |
| grinder_iron_powder_1 | 蓝铁粉末生产 | 蓝铁粉末×1 | 蓝铁块×1 | 2 | — | — |
| grinder_quartz_powder_1 | 紫晶粉末生产 | 紫晶粉末×1 | 紫晶纤维×1 | 2 | — | — |
| grinder_originium_powder_1 | 源石粉末生产 | 源石粉末×1 | 源矿×1 | 2 | — | — |
| grinder_carbon_powder_1 | 碳粉末生产 | 碳粉末×2 | 碳块×1 | 2 | — | — |
| grinder_crystal_powder_1 | 晶体外壳粉末生产 | 晶体外壳粉末×1 | 晶体外壳×1 | 2 | — | — |
| grinder_plant_moss_powder_1_1 | 荞花粉末生产 | 荞花粉末×2 | 荞花×1 | 2 | — | — |
| grinder_plant_moss_powder_2_1 | 柑实粉末生产 | 柑实粉末×2 | 柑实×1 | 2 | — | — |
| grinder_plant_moss_powder_3_1 | 砂叶粉末生产 | 砂叶粉末×3 | 砂叶×1 | 2 | — | — |
| grinder_plant_bbflower_powder_1_1 | 酮化灌木粉末生产 | 酮化灌木粉末×2 | 酮化灌木×1 | 2 | — | — |
| grinder_plant_grass_powder_1_1 | 锦草粉末生产 | 锦草粉末×2 | 锦草×1 | 2 | — | — |
| grinder_plant_grass_powder_2_1 | 芽针粉末生产 | 芽针粉末×2 | 芽针×1 | 2 | — | — |

### 液气转化机 transmuter_1 · 12 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| liquid_transmuter_1_gas_gas_water_1 | 水蒸气转化 | 水蒸气×1 | 清水×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_liquid_liquid_water_1 | 清水转化 | 清水×1 | 水蒸气×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_gas_gas_acid_1 | 酸气转化 | 酸气×1 | 沉积酸×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_liquid_liquid_acid_1 | 沉积酸转化 | 沉积酸×1 | 酸气×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_gas_gas_xiranite_1 | 息壤气转化 | 息壤气×1 | 液化息壤×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_liquid_liquid_xiranite_1 | 液化息壤转化 | 液化息壤×1 | 息壤气×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_gas_gas_xiranite_enr_1 | 重息壤气转化 | 重息壤气×5 | 液化重息壤×2 | 10 | — | 液化息壤 6/min |
| liquid_transmuter_1_liquid_liquid_xiranite_enr_1 | 液化重息壤转化 | 液化重息壤×2 | 重息壤气×5 | 10 | — | 液化息壤 6/min |
| liquid_transmuter_1_gas_gas_copper_1 | 气态赤铜转化 | 气态赤铜×1 | 赤铜溶液×2 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_liquid_liquid_copper_1 | 赤铜溶液转化 | 赤铜溶液×2 | 气态赤铜×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_gas_gas_copper_enr_1 | 气态赫铜转化 | 气态赫铜×1 | 赫铜溶液×1 | 2 | — | 液化息壤 6/min |
| liquid_transmuter_1_liquid_liquid_copper_enr_1 | 赫铜溶液转化 | 赫铜溶液×1 | 气态赫铜×1 | 2 | — | 液化息壤 6/min |

### 固气转化机 transmuter_2 · 12 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| liquid_transmuter_2_gas_gas_xiranite_1 | 息壤气转化 | 息壤气×1 | 息壤×1 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_solid_xiranite_powder_1 | 息壤转化 | 息壤×1 | 息壤气×1 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_gas_gas_xiranite_enr_1 | 重息壤气转化 | 重息壤气×5 | 重息壤×2 | 10 | — | 息壤气 6/min |
| liquid_transmuter_2_solid_xiranite_enr_powder_1 | 重息壤转化 | 重息壤×2 | 重息壤气×5 | 10 | — | 息壤气 6/min |
| liquid_transmuter_2_gas_gas_copper_1 | 气态赤铜转化 | 气态赤铜×1 | 赤铜块×2 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_solid_copper_nugget_1 | 赤铜块转化 | 赤铜块×2 | 气态赤铜×1 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_gas_gas_copper_enr_1 | 气态赫铜转化 | 气态赫铜×2 | 赫铜块×1 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_solid_copper_enr_1 | 赫铜块转化 | 赫铜块×1 | 气态赫铜×2 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_gas_gas_copper_enr2_1 | 气态灼铜转化 | 气态灼铜×1 | 灼铜块×1 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_solid_copper_enr2_1 | 灼铜块转化 | 灼铜块×1 | 气态灼铜×1 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_activity_copper_poly_1 | 实验息壤铜锭转化 | 实验息壤铜锭×1 | 实验息壤铜气×1 | 2 | — | 息壤气 6/min |
| liquid_transmuter_2_activity_copper_poly_gas_1 | 实验息壤铜气转化 | 实验息壤铜气×1 | 实验息壤铜锭×1 | 2 | — | 息壤气 6/min |

### 塑形机 shaper_1 · 11 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| shaper_gas_copper_jar_1 | 赤铜耐压罐生产 | 赤铜耐压罐×1 | 赤铜块×2+惰气×1 | 2 | — | — |
| shaper_iron_bottle_1 | 蓝铁瓶生产 | 蓝铁瓶×1 | 蓝铁块×2 | 2 | — | — |
| shaper_gas_activity_xiranite_enr_box_1 | 实验龙泡泡重壳生产 | 实验龙泡泡重壳×1 | 实验重息壤块×1+惰气×5 | 10 | — | — |
| shaper_glass_bottle_1 | 紫晶质瓶生产 | 紫晶质瓶×1 | 紫晶纤维×2 | 2 | — | — |
| shaper_iron_enr_bottle_1 | 钢质瓶生产 | 钢质瓶×1 | 钢块×2 | 2 | — | — |
| shaper_glass_enr_bottle_1 | 高晶质瓶生产 | 高晶质瓶×1 | 高晶纤维×2 | 2 | — | — |
| shaper_copper_bottle_1 | 赤铜瓶生产 | 赤铜瓶×1 | 赤铜块×2 | 2 | — | — |
| shaper_copper_enr_bottle_1 | 赫铜瓶生产 | 赫铜瓶×1 | 赫铜块×2 | 2 | — | — |
| shaper_activity_xiranite_bottle_1 | 实验息壤瓶生产 | 实验息壤瓶×1 | 息壤×2 | 2 | — | — |
| shaper_activity_xiranite_enr_bottle_1 | 实验重息壤瓶生产 | 实验重息壤瓶×2 | 重息壤×1 | 20 | — | — |
| shaper_activity_xiranite_box_1 | 实验龙泡泡外壳生产 | 实验龙泡泡外壳×1 | 实验息壤块×1 | 2 | — | — |

### 配件机 component_mc_1 · 10 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| component_iron_cmpt_1 | 铁制零件生产 | 铁制零件×1 | 蓝铁块×1 | 2 | — | — |
| component_glass_cmpt_1 | 紫晶零件生产 | 紫晶零件×1 | 紫晶纤维×1 | 2 | — | — |
| component_iron_enr_cmpt_1 | 钢制零件生产 | 钢制零件×1 | 钢块×1 | 2 | — | — |
| component_glass_enr_cmpt_1 | 高晶零件生产 | 高晶零件×1 | 高晶纤维×1 | 2 | — | — |
| component_copper_cmpt_1 | 赤铜零件生产 | 赤铜零件×1 | 赤铜块×1 | 2 | — | — |
| component_copper_enr_cmpt_1 | 赫铜零件生产 | 赫铜零件×1 | 赫铜块×5 | 10 | — | — |
| component_activity_xiranite_cmpt_1 | 实验息壤零件生产 | 实验息壤零件×1 | 息壤×1 | 2 | — | — |
| component_activity_xiranite_enr_cmpt_1 | 实验重息壤零件生产 | 实验重息壤零件×2 | 重息壤×1 | 20 | — | — |
| component_copper_enr2_cmpt_1 | 灼铜零件生产 | 灼铜零件×1 | 灼铜块×5 | 10 | — | — |
| component_activity_copper_poly_cmpt | 实验息壤铜零件生产 | 实验息壤铜零件×1 | 实验息壤铜锭×5 | 10 | — | — |

### 采种机 seedcollector_1 · 10 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| seedcollector_plant_moss_1_1 | 荞花种子生产 | 荞花种子×2 | 荞花×1 | 2 | — | — |
| seedcollector_plant_moss_2_1 | 柑实种子生产 | 柑实种子×2 | 柑实×1 | 2 | — | — |
| seedcollector_plant_moss_3_1 | 砂叶种子生产 | 砂叶种子×2 | 砂叶×1 | 2 | — | — |
| seedcollector_plant_bbflower_1 | 酮化树种生产 | 酮化树种×2 | 酮化灌木×1 | 2 | — | — |
| seedcollector_plant_grass_1_1 | 锦草种子生产 | 锦草种子×1 | 锦草×1 | 2 | — | — |
| seedcollector_plant_grass_2_1 | 芽针种子生产 | 芽针种子×1 | 芽针×1 | 2 | — | — |
| seedcollector_plant_sp_1 | 灰芦麦种子生产 | 灰芦麦种子×2 | 灰芦麦×1 | 2 | — | — |
| seedcollector_plant_sp_2 | 苦叶椒种子生产 | 苦叶椒种子×2 | 苦叶椒×1 | 2 | — | — |
| seedcollector_plant_sp_3 | 琼叶参种子生产 | 琼叶参种子×2 | 琼叶参×1 | 2 | — | — |
| seedcollector_plant_sp_4 | 金石稻种子生产 | 金石稻种子×2 | 金石稻×1 | 2 | — | — |

### 反应池 mix_pool_1 · 8 条(并发 5)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| pool_liquid_plant_grass_1_1 | 锦草溶液合成（液体） | 锦草溶液×1 | 锦草粉末×1+清水×1 | 2 | — | — |
| pool_liquid_plant_grass_2_1 | 芽针溶液合成（液体） | 芽针溶液×1 | 芽针粉末×1+清水×1 | 2 | — | — |
| pool_liquid_liquid_xiranite_1 | 液化息壤合成（液体） | 液化息壤×1 | 息壤×1+清水×1 | 2 | — | — |
| pool_liquid_xiranite_enr_1 | 液化重息壤合成（液体） | 液化重息壤×1 | 重息壤×1+沉积酸×1 | 2 | — | — |
| pool_liquid_copper_1 | 赤铜溶液合成（液体） | 赤铜溶液×1 | 赤铜粉末×1+沉积酸×1 | 2 | — | — |
| pool_liquid_xiranite_poly_1 | 壤晶废液合成（液体） | 壤晶废液×1+惰性壤晶废液×1 | 液化息壤×1+污水×1 | 2 | — | — |
| pool_xiranite_poly_1 | 壤晶合成（液体） | 壤晶×1+污水×1 | 壤晶废液×2+蓝铁粉末×1 | 2 | — | — |
| pool_copper_enr_1 | 赫铜块合成（液体） | 赫铜块×1+污水×1 | 赫铜溶液×2+蓝铁粉末×1 | 2 | — | — |

### 扩容反应池 mix_pool_2 · 8 条(并发 8)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| pool_liquid_plant_grass_1_2 | 锦草溶液合成（液体） | 锦草溶液×1 | 锦草粉末×1+清水×1 | 2 | — | — |
| pool_liquid_plant_grass_2_2 | 芽针溶液合成（液体） | 芽针溶液×1 | 芽针粉末×1+清水×1 | 2 | — | — |
| pool_liquid_liquid_xiranite_2 | 液化息壤合成（液体） | 液化息壤×1 | 息壤×1+清水×1 | 2 | — | — |
| pool_liquid_xiranite_enr_2 | 液化重息壤合成（液体） | 液化重息壤×1 | 重息壤×1+沉积酸×1 | 2 | — | — |
| pool_liquid_copper_2 | 赤铜溶液合成（液体） | 赤铜溶液×1 | 赤铜粉末×1+沉积酸×1 | 2 | — | — |
| pool_liquid_xiranite_poly_2 | 壤晶废液合成（液体） | 壤晶废液×1+惰性壤晶废液×1 | 液化息壤×1+污水×1 | 2 | — | — |
| pool_xiranite_poly_2 | 壤晶合成（液体） | 壤晶×1+污水×1 | 壤晶废液×2+蓝铁粉末×1 | 2 | — | — |
| pool_copper_enr_2 | 赫铜块合成（液体） | 赫铜块×1+污水×1 | 赫铜溶液×2+蓝铁粉末×1 | 2 | — | — |

### 研磨机 thickener_1 · 7 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| thickener_iron_enr_powder_1 | 致密蓝铁粉末生产 | 致密蓝铁粉末×1 | 蓝铁粉末×2+砂叶粉末×1 | 2 | — | — |
| thickener_quartz_enr_powder_1 | 高晶粉末生产 | 高晶粉末×1 | 紫晶粉末×2+砂叶粉末×1 | 2 | — | — |
| thickener_originium_enr_powder_1 | 致密源石粉末生产 | 致密源石粉末×1 | 源石粉末×2+砂叶粉末×1 | 2 | — | — |
| thickener_carbon_enr_powder_1 | 致密碳粉末生产 | 致密碳粉末×1 | 碳粉末×2+砂叶粉末×1 | 2 | — | — |
| thickener_crystal_enr_powder_1 | 致密晶体粉末生产 | 致密晶体粉末×1 | 晶体外壳粉末×2+砂叶粉末×1 | 2 | — | — |
| thickener_plant_moss_enr_powder_1_1 | 细磨荞花粉末生产 | 细磨荞花粉末×1 | 荞花粉末×2+砂叶粉末×1 | 2 | — | — |
| thickener_plant_moss_enr_powder_2_1 | 细磨柑实粉末生产 | 细磨柑实粉末×1 | 柑实粉末×2+砂叶粉末×1 | 2 | — | — |

### 装备原件机 winder_1 · 7 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| winder_equip_script_1 | 紫晶装备原件合成 | 紫晶装备原件×1 | 晶体外壳×5+紫晶纤维×5 | 10 | — | — |
| winder_equip_script_2 | 蓝铁装备原件合成 | 蓝铁装备原件×1 | 晶体外壳×10+蓝铁块×10 | 10 | — | — |
| winder_equip_script_3 | 高晶装备原件合成 | 高晶装备原件×1 | 密制晶体×10+高晶纤维×10 | 10 | — | — |
| winder_equip_script_4 | 息壤装备原件合成 | 息壤装备原件×1 | 密制晶体×10+息壤×10 | 10 | — | — |
| winder_equip_script_4_1 | 赤铜装备原件合成 | 赤铜装备原件×1 | 赤铜零件×10+息壤×10 | 10 | — | — |
| winder_equip_script_4_2 | 赫铜装备原件合成 | 赫铜装备原件×1 | 赫铜零件×2+重息壤×2 | 10 | — | — |
| winder_equip_script_4_3 | 灼铜装备原件合成 | 灼铜装备原件×1 | 灼铜零件×1+重息壤×2 | 10 | — | — |

### 提纯机 liquid_purifier_1 · 6 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| liquid_purifier_gas_xiranite_enr_2 | 重息壤气提纯 | 重息壤气×1 | 息壤气×2+分离芯×1 | 2 | 稳定环境 | — |
| liquid_purifier_xiranite_poly_1 | 壤晶废液提纯 | 壤晶废液×1+清水×1 | 惰性壤晶废液×4 | 2 | — | — |
| liquid_purifier_copper_enr_1 | 赫铜溶液提纯 | 赫铜溶液×1+沉积酸×1 | 赤铜溶液×4 | 2 | — | — |
| liquid_purifier_gas_copper_enr_2 | 气态赫铜提纯 | 气态赫铜×2 | 气态赤铜×2+分离芯×1 | 2 | 稳定环境 | — |
| liquid_purifier_gas_xiranite_enr_1 | 重息壤气提纯 | 重息壤气×1 | 息壤气×2+分离芯×2 | 2 | — | — |
| liquid_purifier_gas_copper_enr_1 | 气态赫铜提纯 | 气态赫铜×2 | 气态赤铜×2+分离芯×2 | 2 | — | — |

### 种植机 planter_1 · 6 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| planter_plant_grass_1_1 | 锦草生产 | 锦草×2 | 锦草种子×1+清水×1 | 2 | — | — |
| planter_plant_moss_1_1 | 荞花生产 | 荞花×1 | 荞花种子×1 | 2 | — | — |
| planter_plant_grass_2_1 | 芽针生产 | 芽针×2 | 芽针种子×1+清水×1 | 2 | — | — |
| planter_plant_moss_2_1 | 柑实生产 | 柑实×1 | 柑实种子×1 | 2 | — | — |
| planter_plant_moss_3_1 | 砂叶生产 | 砂叶×1 | 砂叶种子×1 | 2 | — | — |
| planter_plant_bbflower_1 | 酮化灌木生产 | 酮化灌木×1 | 酮化树种×1 | 2 | — | — |

### 天有洪炉 xiranite_oven_1 · 4 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| xiranite_oven_xiranite_powder_1 | 息壤生产 | 息壤×1 | 稳定碳块×2+清水×1 | 2 | — | — |
| xiranite_oven_xiranite_powder_2 | 息壤生产 | 息壤×1 | 碳块×1+清水×1 | 2 | 稳定环境 | — |
| xiranite_oven_xiranite_enr_powder_1 | 重息壤生产 | 重息壤×1 | 息壤×10+壤晶废液×5 | 10 | — | — |
| xiranite_oven_muck_xiranite_1 | 膨地啪生产 | 膨地啪×1 | 驮兽粪便×1+液化息壤×1 | 2 | — | — |

### 气体反应炉 gas_reactor_1 · 2 条(并发 1)

| 配方 | 描述 | 产物 | 原料 | 耗时(s) | 环境 | 维持 |
|---|---|---|---|---|---|---|
| gas_reactor_gas_copper_enr2_1 | 气态灼铜生产 | 气态灼铜×1 | 气态赫铜×2+息壤气×1 | 2 | 酸性环境 | — |
| gas_reactor_activity_copper_poly_gas_1 | 实验息壤铜气生产 | 实验息壤铜气×1 | 气态赤铜×2+息壤气×1 | 2 | 稳定环境 | — |

### 手工(manual 站点,102 条;伪设施,无 machineId,不进容量警告)

| 配方 | 名称 | 产物 | 原料 |
|---|---|---|---|
| handwork_bottled_flower1spc_1 | 小瓶荞复锭剂 | 小瓶荞复锭剂×1 | 荞愈药粉×5+紫晶质瓶×5 |
| handwork_bottled_flower1spc_2 | 大瓶荞复锭剂 | 大瓶荞复锭剂×1 | 荞愈药粉×10+蓝铁瓶×10 |
| handwork_bottled_flower1spc_3 | 精选荞复锭剂 | 精选荞复锭剂×1 | 荞愈药粉×10+钢质瓶×10 |
| handwork_bottled_flower2spc_1 | 小瓶柑实冲剂 | 小瓶柑实冲剂×1 | 柑实冲剂×5+紫晶质瓶×5 |
| handwork_bottled_flower2spc_2 | 大瓶柑实冲剂 | 大瓶柑实冲剂×1 | 柑实冲剂×10+蓝铁瓶×10 |
| handwork_bottled_flower2spc_3 | 精选柑实冲剂 | 精选柑实冲剂×1 | 柑实冲剂×10+钢质瓶×10 |
| handwork_bottled_food_1 | 柑实罐头 | 柑实罐头×1 | 柑实粉末×5+紫晶质瓶×5 |
| handwork_bottled_food_2 | 优质柑实罐头 | 优质柑实罐头×1 | 柑实粉末×10+蓝铁瓶×10 |
| handwork_bottled_grass1spc_1 | 锦草凉茶 | 锦草凉茶×1 | 蓬茸锦草粉末×5+蓝铁瓶×10 |
| handwork_bottled_grass1spc_2 | 大瓶锦草凉茶 | 大碗锦草凉茶×1 | 蓬茸锦草粉末×5+钢质瓶×10 |
| handwork_bottled_grass2spc_1 | 芽针喷剂 | 芽针喷剂×1 | 荆刺芽针粉末×5+蓝铁瓶×10 |
| handwork_bottled_grass2spc_2 | 大瓶芽针喷剂 | 大瓶芽针喷剂×1 | 荆刺芽针粉末×5+钢质瓶×10 |
| handwork_bottled_insec1_1 | 刻术瓶 | 刻术瓶×1 | 紫晶质瓶×1+萤壳虫×1 |
| handwork_bottled_insec1_2 | 刻术铁瓶 | 刻术铁瓶×1 | 蓝铁瓶×1+萤壳虫×2 |
| handwork_bottled_insec2_1 | 附术瓶 | 附术瓶×1 | 紫晶质瓶×1+灼壳虫×1 |
| handwork_bottled_insec2_2 | 附术铁瓶 | 附术铁瓶×1 | 蓝铁瓶×1+灼壳虫×2 |
| handwork_bottled_moss_1_2_1 | 意乱药剂 | 意乱药剂×1 | 荞花粉末×2+柑实冲剂×2+紫晶质瓶×1 |
| handwork_bottled_moss_2_animal_1 | 怪味肉酱 | 怪味肉酱×1 | 柑实粉末×2+兽肉×2+紫晶质瓶×1 |
| handwork_bottled_rec_hp_1 | 荞愈胶囊 | 荞愈胶囊×1 | 荞花粉末×5+紫晶质瓶×5 |
| handwork_bottled_rec_hp_2 | 优质荞愈胶囊 | 优质荞愈胶囊×1 | 荞花粉末×10+蓝铁瓶×10 |
| handwork_corp1_animal_1 | 谷地馅饼 | 谷地馅饼×1 | 灰芦麦×8+兽肉×4 |
| handwork_corp2_animal_1 | 辣炒肉丁 | 辣炒肉丁×1 | 苦叶椒×8+兽肉×4 |
| handwork_corp3_animal_1 | 清炖兽排参须汤 | 清炖兽排参须汤×1 | 琼叶参×8+兽肉×4 |
| handwork_corp3_grass1_1 | 正本补元汤剂 | 正本补元汤剂×1 | 琼叶参×8+锦草粉末×8 |
| handwork_corp4_animal_1 | 武陵炒饭 | 武陵炒饭×1 | 金石稻×8+兽肉×4 |
| handwork_corp4_grass2_1 | 锦素炒饭 | 锦素炒饭×1 | 金石稻×8+芽针粉末×8 |
| handwork_plant_grass_powder_1 | 锦草粉末 | 锦草粉末×2 | 锦草×1 |
| handwork_plant_grass_powder_2 | 芽针粉末 | 芽针粉末×2 | 芽针×1 |
| handwork_plant_grass_spc_powder_1 | 蓬茸锦草粉末 | 蓬茸锦草粉末×2 | 蓬茸锦草×1 |
| handwork_plant_grass_spc_powder_2 | 荆刺芽针粉末 | 荆刺芽针粉末×2 | 荆刺芽针×1 |
| handwork_plant_moss_powder_1 | 荞花粉末 | 荞花粉末×2 | 荞花×1 |
| handwork_plant_moss_powder_2 | 柑实粉末 | 柑实粉末×2 | 柑实×1 |
| handwork_plant_moss_spc_powder_1 | 荞愈药粉 | 荞愈药粉×2 | 映火荞花×1 |
| handwork_plant_moss_spc_powder_2 | 柑实冲剂 | 柑实冲剂×2 | 黯银柑实×1 |
| handwork_port_soil_bbflower_1 | 酮化灌木田块 | 酮化灌木田块×1 | 酮化树种×1+碳块×1 |
| handwork_port_soil_grass_1 | 锦草田块 | 锦草田块×1 | 锦草种子×1+碳块×1 |
| handwork_port_soil_grass_2 | 芽针田块 | 芽针田块×1 | 芽针种子×1+碳块×1 |
| handwork_port_soil_moss_1 | 荞花田块 | 荞花田块×1 | 荞花种子×1+碳块×1 |
| handwork_port_soil_moss_2 | 柑实田块 | 柑实田块×1 | 柑实种子×1+碳块×1 |
| handwork_port_soil_moss_3 | 砂叶田块 | 砂叶田块×1 | 砂叶种子×1+碳块×1 |
| handwork_port_soil_sp_1 | 灰芦麦田块 | 灰芦麦田块×1 | 灰芦麦种子×1+碳块×1 |
| handwork_port_soil_sp_2 | 苦叶椒田块 | 苦叶椒田块×1 | 苦叶椒种子×1+碳块×1 |
| handwork_port_soil_sp_3 | 琼叶参田块 | 琼叶参田块×1 | 琼叶参种子×1+碳块×1 |
| handwork_port_soil_sp_4 | 金石稻田块 | 金石稻田块×1 | 金石稻种子×1+碳块×1 |
| hdwk_agfly_1_agmelee_1_moss_2_1 | 星融果冻 | 星融果冻×1 | 中空异香石×1+坚硬异香石×1+柑实粉末×1 |
| hdwk_agmelee_1_moss_1_lbmob_1_1 | 仿荤烩荞花 | 仿荤烩荞花×1 | 坚硬异香石×1+荞花×1+草籽干粉×1 |
| hdwk_agmelee_1_sp_2_slimeml_1_1 | 爆辣焗烤源石虫 | 爆辣焗烤源石虫×1 | 坚硬异香石×1+虫肉×1+苦叶椒×1 |
| hdwk_agrange_1_erhound_1_sp_1_1 | 雅各布的遗产 | 雅各布的遗产×1 | 高能异香石×1+刺鼻干肉×1+灰芦麦×1 |
| hdwk_agrange_1_lbshamman_bottled_1 | 简易镇痛药膏 | 简易镇痛药膏×1 | 高能异香石×1+软骨碎屑×1+紫晶质瓶×1 |
| hdwk_agrange_1_moss_2_lbmob_1_1 | 手工怪味酸糖 | 手工怪味酸糖×1 | 高能异香石×1+柑实粉末×1+草籽干粉×1 |
| hdwk_corp4_spc | 罗德岛特制口粮 | 罗德岛特制口粮×1 | 坚韧的水×1+金石稻×2+兽肉×1 |
| hdwk_dog_1_slimeml_1_1 | 炖肉会议 | 炖肉会议×1 | 兽肉×1+虫肉×1 |
| hdwk_dog_hsmob_corp_1 | 烂肉面 | 田家特色烂肉面×1 | 兽肉×2+新笋×2+灰芦麦×2 |
| hdwk_erhound_1_agmelee_1_moss_1_1 | 雾火之花 | 雾火之花×1 | 刺鼻干肉×1+坚硬异香石×1+荞花粉末×1 |
| hdwk_ethillu_1_wgslime_1_wgthorns_1_1 | 回响秘剂 | 回响秘剂×1 | 回响尘埃×1+坚韧的水×1+天然气泡水×1 |
| hdwk_firebat_1_agrange_1_1 | 可食用巢雕 | 可食用巢雕×1 | 异色油脂×1+高能异香石×1 |
| hdwk_hscrane_1_hsmob_1_grass_1_1 | 潘师傅蛋羹 | 潘师傅蛋羹×1 | 竹林虫蛹×1+新笋×1+锦草粉末×1 |
| hdwk_hsfly_1_slimeml_1_hsmob_1_1 | 清炖息壤球 | 清炖息壤球×1 | 水灯虫的灯坠×1+新笋×1+虫肉×1 |
| hdwk_hshog_1_hsmob_1_slimeml_1_1 | 武陵乱炒 | 武陵乱炒×1 | 球刺兽的肝脏×1+新笋×1+金石稻×1 |
| hdwk_hsmob_1_dog_1_1 | 竹笋炒肉 | 竹笋炒肉×1 | 新笋×1+兽肉×1+琼叶参×1 |
| hdwk_hsmob_1_grass_2_1 | 炝炒时蔬 | 炝炒时蔬×1 | 新笋×1+芽针粉末×1+琼叶参×1 |
| hdwk_jzmonk_1_hsmob_1_1 | 陈皮拌笋 | 陈皮拌笋×1 | 百年陈皮×1+新笋×2 |
| hdwk_klbuds_1_hsfly_1_1 | 洗灾秘剂 | 洗灾秘剂×1 | 残影露滴×1+水灯虫的灯坠×1 |
| hdwk_klcreatures_1_wgthorns_1_1 | 蓄石秘剂 | 蓄石秘剂×1 | 影兽衔石×1+天然气泡水×1 |
| hdwk_lbmob_1_dog_1_moss_1_1 | 塞什卡风肉排 | 塞什卡风肉排×1 | 草籽干粉×1+兽肉×1+荞花粉末×1 |
| hdwk_lbmob_1_lbshamman_1_sp_1_1 | 软骨饼干 | 软骨饼干×1 | 草籽干粉×1+软骨碎屑×1+灰芦麦×1 |
| hdwk_lbmob_1_moss_2_bottled_1 | 秘方醒神茶 | 秘方醒神茶×1 | 草籽干粉×1+柑实粉末×1+紫晶质瓶×1 |
| hdwk_lbshamman_1_agmelee_1_1 | 速食骨汤 | 速食骨汤×1 | 软骨碎屑×1+坚硬异香石×1 |
| hdwk_lbshield_1_slimeml_1_dog_1_1 | 约翰老爹汉堡 | 约翰老爹汉堡×1 | 苦涩麦粉×1+虫肉×1+兽肉×1 |
| hdwk_mimicw_1_moss_1_moss_2_1 | 开工日肉汤 | 开工日肉汤×1 | 虬兽的须×1+荞花粉末×1+柑实粉末×1 |
| hdwk_plant_crylplant_1_1 | 晶化多齿叶 | 晶化多齿叶×2 | 至晶多齿叶×1 |
| hdwk_plant_crylplant_1_1_ap | 晶化多齿叶 | 晶化多齿叶×3 | 至晶多齿叶×1+理智×10 |
| hdwk_plant_crylplant_1_2 | 纯晶多齿叶 | 纯晶多齿叶×2 | 至晶多齿叶×1 |
| hdwk_plant_crylplant_1_2_ap | 纯晶多齿叶 | 纯晶多齿叶×3 | 至晶多齿叶×1+理智×10 |
| hdwk_plant_mushroom_1_1 | 轻红柱状菌 | 轻红柱状菌×2 | 重红柱状菌×1 |
| hdwk_plant_mushroom_1_1_ap | 轻红柱状菌 | 轻红柱状菌×3 | 重红柱状菌×1+理智×10 |
| hdwk_plant_mushroom_1_2 | 中红柱状菌 | 中红柱状菌×2 | 重红柱状菌×1 |
| hdwk_plant_mushroom_1_2_ap | 中红柱状菌 | 中红柱状菌×3 | 重红柱状菌×1+理智×10 |
| hdwk_plant_spcstone_1_1 | 轻黯石 | 轻黯石×2 | 重黯石×1 |
| hdwk_plant_spcstone_1_1_sp | 轻黯石 | 轻黯石×3 | 重黯石×1+理智×10 |
| hdwk_plant_spcstone_1_2 | 中黯石 | 中黯石×2 | 重黯石×1 |
| hdwk_plant_spcstone_1_2_sp | 中黯石 | 中黯石×3 | 重黯石×1+理智×10 |
| hdwk_slimeml_1_agrange_1_moss_2_1 | 小蜜虫布丁 | 小蜜虫布丁×1 | 虫肉×1+高能异香石×1+柑实粉末×1 |
| hdwk_slimeml_1_erhound_1_agfly_1_1 | 手撕虫肉 | 手撕虫肉×1 | 虫肉×1+刺鼻干肉×1+中空异香石×1 |
| hdwk_slwood_1_hshog_1_1 | 香焗兽肝 | 香焗兽肝×1 | 虫角嫩枝×2+球刺兽的肝脏×1 |
| hdwk_sp_1_moss_1_agmelee_1_1 | 枢纽区应急餐 | 枢纽区应急餐×1 | 荞花粉末×1+坚硬异香石×1+灰芦麦×1 |
| hdwk_sp_2_moss_2_agrange_1_1 | 爆辣腌渍水果 | 爆辣腌渍水果×1 | 柑实粉末×1+高能异香石×1+苦叶椒×1 |
| hdwk_wgshoal_1_grass_1_grass_2_1 | 小糖画 | 小糖画×1 | 甜腻黑水×1+锦草粉末×1+芽针粉末×1 |
| hdwk_wgslime_1_hsmob_1_grass_2_1 | 龙泡泡蔬菜冻 | 龙泡泡蔬菜冻×1 | 坚韧的水×1+新笋×1+芽针粉末×1 |
| hdwk_wgslime_1_wgthorns_1_1 | 神秘气泡饮料 | 神秘气泡饮料×1 | 坚韧的水×1+天然气泡水×1 |
| hdwk_wgthorns_1_hshog_1_hsmob_1_1 | 油爆“双脆” | 油爆“双脆”×1 | 天然气泡水×1+球刺兽的肝脏×1+新笋×1 |
| item_arrow_chip_bomb | 燃松之脂 | 燃松之脂×1 | 灼铜零件×10 |
| item_arrow_chip_frozen | 寒冰之簇 | 寒冰之簇×1 | 灼铜零件×10 |
| item_arrow_chip_multiple | 游荡之声 | 游荡之声×1 | 灼铜零件×10 |
| item_arrow_chip_penetrate | 破曙之光 | 破曙之光×1 | 灼铜零件×10 |
| item_arrow_chip_shield_breaker | 蛮兽之怒 | 蛮兽之怒×1 | 灼铜零件×10 |
| item_device_balloon_recycle_1 | 浮空回收器Ⅰ | 浮空回收器Ⅰ×1 | 赤铜耐压罐×10 |
| item_device_balloon_recycle_2 | 浮空回收器Ⅱ | 浮空回收器Ⅱ×1 | 浮空回收器Ⅰ×1+分离芯×50 |
| item_device_balloon_recycle_3 | 浮空回收器Ⅲ | 浮空回收器Ⅲ×1 | 浮空回收器Ⅱ×1+灼铜零件×10 |
| item_device_xiranite_nexus_2 | 枢壤仪·扩容Ⅰ型 | 枢壤仪·扩容Ⅰ型×1 | 枢壤仪×1+赤铜耐压罐×20 |
| item_device_xiranite_nexus_3 | 枢壤仪·扩容Ⅱ型 | 枢壤仪·扩容Ⅱ型×1 | 枢壤仪·扩容Ⅰ型×1+赤铜耐压罐×50+分离芯×50 |
| item_device_xiranite_radar_1 | 侵蚀瘴扫描插件 | 侵蚀瘴扫描插件×1 | 赤铜耐压罐×20 |

### 飞船(spaceship 站点,8 条;伪设施,无 machineId,不进容量警告)

| 配方 | 名称 | 产物 | 原料 |
|---|---|---|---|
| mfg_exp_1_1 | 干员经验素材 | 初级作战记录×1 | (无) |
| mfg_exp_1_2 | 干员经验素材 | 中级作战记录×2 | (无) |
| mfg_exp_1_3 | 干员经验素材 | 高级作战记录×12 | (无) |
| mfg_exp_2_1 | 干员经验素材 | 初级认知载体×5 | (无) |
| mfg_exp_2_2 | 干员经验素材 | 高级认知载体×30 | (无) |
| mfg_weapon_exp_1 | 武器经验素材 | 武器检查单元×1 | (无) |
| mfg_weapon_exp_2 | 武器经验素材 | 武器检查装置×2 | (无) |
| mfg_weapon_exp_3 | 武器经验素材 | 武器检查套组×12 | (无) |

## ⚠ 警告 · 气体环境(gasEnv ≠ 0,需气体散布机供气)

以下 5 条配方需对应气体环境;一台散布机 6/min,最多覆盖 4 台同环境设备(JamboChen 口径:13×13 光环最佳填充):

| 配方 | 机器 | 环境 | 供气气体 |
|---|---|---|---|
| gas_reactor_activity_copper_poly_gas_1 | 气体反应炉 | 稳定环境 | 惰气 |
| liquid_purifier_gas_copper_enr_2 | 提纯机 | 稳定环境 | 惰气 |
| liquid_purifier_gas_xiranite_enr_2 | 提纯机 | 稳定环境 | 惰气 |
| xiranite_oven_xiranite_powder_2 | 天有洪炉 | 稳定环境 | 惰气 |
| gas_reactor_gas_copper_enr2_1 | 气体反应炉 | 酸性环境 | 酸气 |

## ⚠ 警告 · 转化机维持气体

转化机运行需持续通入息壤系气体 6/min/台、上限 30(MACHINE_UPKEEP;数据集 machineConsume 24 条佐证):

| 机器 | machineId | 维持气体 | 速率/台 | 上限 | 配方数 |
|---|---|---|---|---|---|
| 液气转化机 | transmuter_1 | 液化息壤 | 6/min | 30 | 12 |
| 固气转化机 | transmuter_2 | 息壤气 | 6/min | 30 | 12 |

## ⚠ 警告 · 供电(燃料口径,不做供需求解)

机器功耗(FactoryBuildingTable.powerConsume,needPower 过滤):

| 功耗 | 机器数 | 机器 |
|---|---|---|
| 5 | 2 | 精炼炉、粉碎机 |
| 10 | 3 | 塑形机、采种机、装备原件机 |
| 20 | 5 | 灌装机、拆解机、封装机、配件机、种植机 |
| 50 | 7 | 液气转化机、固气转化机、反应池、研磨机、提纯机、天有洪炉、气体反应炉 |
| 100 | 1 | 扩容反应池 |

发电燃料参考(热能池燃料口径;power_station_1 的 FactoryPowerStationTable.powerProvide=150 不采用):

| 燃料 | id | 功率 | 燃烧时长(s) | 消耗(件/min/台) |
|---|---|---|---|---|
| 源矿 | item_originium_ore | 50 | 8 | 7.5 |
| 低容谷地电池 | item_proc_battery_1 | 220 | 40 | 1.5 |
| 中容谷地电池 | item_proc_battery_2 | 420 | 40 | 1.5 |
| 高容谷地电池 | item_proc_battery_3 | 1100 | 40 | 1.5 |
| 低容武陵电池 | item_proc_battery_4 | 1600 | 40 | 1.5 |
| 中容武陵电池 | item_proc_battery_5 | 3200 | 40 | 1.5 |

注:源矿功率密度过低,JamboChen 产线计算刻意排除,仅列参考。

## ⚠ 警告 · 容量校验(--solve / --alloc 输入;只警告不求解)

接入求解平面解:11 条机器配方(速率(per_min)口径)。

| 机器 | 并发 | Σ占空比 | 需台数(槽位口径) | 需台数(求解器口径) | 已分配 | 占用 |
|---|---|---|---|---|---|---|
| 精炼炉 | 1 | 1600% | 16 | 16 | 0 | 16 |
| 封装机 | 1 | 1000% | 10 | 10 | 0 | 10 |
| 粉碎机 | 1 | 10333.3% | 104 | 104 | 0 | 104 |
| 液气转化机 | 1 | 2000% | 20 | 20 | 0 | 20 |
| 反应池 | 5 | 1600% | 4 | 16 | 0 | 4 |
| 扩容反应池 | 8 | 1000% | 2 | 10 | 0 | 2 |
| 研磨机 | 1 | 4000% | 40 | 40 | 0 | 40 |
| 提纯机 | 1 | 400% | 4 | 4 | 0 | 4 |

- 机器需求:精炼炉 需 16 台(未预分配;Σ占空比 1600% ÷ 并发 1)
- 机器需求:封装机 需 10 台(未预分配;Σ占空比 1000% ÷ 并发 1)
- 机器需求:粉碎机 需 104 台(未预分配;Σ占空比 10333.3% ÷ 并发 1)
- 机器需求:液气转化机 需 20 台(未预分配;Σ占空比 2000% ÷ 并发 1)
- 机器需求:反应池 需 4 台(未预分配;Σ占空比 1600% ÷ 并发 5)
- 机器需求:扩容反应池 需 2 台(未预分配;Σ占空比 1000% ÷ 并发 8)
- 机器需求:研磨机 需 40 台(未预分配;Σ占空比 4000% ÷ 并发 1)
- 机器需求:提纯机 需 4 台(未预分配;Σ占空比 400% ÷ 并发 1)
- 供电需求 4400(Σ占用×功耗);热能池台数以 --alloc 手动输入为准(供给 = Σ 燃料功率 × 台数)

消耗侧(燃料/气体,整台全额口径):
- 液气转化机 维持 液化息壤 120/min(20 台 × 6,整台全额)

⚠ 转化机供气超上限:液化息壤 120/min > 30(consumeRateUpperLimit;20 台 × 6/min,超限口径按封顶计)
