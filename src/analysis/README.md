# src/analysis · 进阶分析

基于 `data/` 的数据集做**进阶分析**(区别于 `src/collection/` 的采集与初步处理):
统计数据之外的二次计算与建模,例如:

- 干员 DPS / 技能数值计算(输入 SkillPatchTable 加工结果 + 成长曲线)
- 掉落概率、养成消耗曲线拟合
- 生产产线规划(线性规划,参考 endfield-calc 的 LP 求解器)
- 材料需求倒推(Borg 图遍历 recipes/ 数据集)

## 约定

- 只读 `data/` 数据集目录(`data/<产物>/`,每条一个 `<id>.json` + 轻量索引 `index.json`)+
  `data/*.json`(meta/versions);原始表由 collection 直接经本地仓库读取,原始数据的加工归 `src/collection/`
- 产物写回 `data/analysis/` 或 `reports/`
- 复杂分析脚本建议一个主题一个文件,并以 `analysis.<topic>` 可导入形式组织
- 统一入口:`poetry run enddata analysis <topic>`(见 `src/enddata/cli.py`)

## 已有脚本

- **team_comp.py — 配队分析**(`enddata analysis team`):解析每名干员的技能/天赋/潜能
  (技能 = 满级 blackboard + 描述文案,天赋 = talentNodeMap 被动节点,
  潜能 = potentials[].desc;描述中 {占位符} 经 `tools/placeholders.py` 回填
  满级实际数值——采集/分析共用,数据集缺值保留原文并在运行末尾汇总),
  提炼每条描述的**需求资源**(战技技力/终结技能量/
  触发与消耗状态)与**产出资源**(技力/终结技能量/失衡值/治疗护盾/附着与异常状态)。
  产物:`reports/team-analysis.md`(报告,只保留逐干员技能资源解析一张表)。
  文案解析采用「剥离标签 → 需求/产出两张 regex 表宽松匹配 → 后处理函数精筛」:
  正则以命名组 `demand`/`produce` 捕获片段
  (`_DEMAND_PATTERNS`/`_PRODUCE_PATTERNS`),新句式加一条即可,勿在流程里加特判。

- **gacha.py — 抽卡分析**(`enddata analysis gacha`):寻访概率计算,类架构 =
  `GachaPool` 基类(`pull()` 单抽状态机:每抽更新全局状态 GachaGlobalState 的
  6★/5★保底计数与已拥有干员 owned,以及实例上的当期卡池状态 —— pulls 累计寻访
  即大保底计数、up_got、赠送十连档位)+ 五类卡池子类(限定/复刻/联合/常驻/新手,
  差异全部为类属性,概率字段名与源表 GachaCharPoolTypeTable 一致,单位 = 每百万
  分率;采集侧暂无 gacha 数据集,参数内嵌注明出处)。`POOLS` 按游戏版本给出各期
  卡池对象(配置单例,模拟前 `reset()`;安排 = GachaCharPoolTable 快照,池名经
  i18n 反查)。
  规则口径:6★ 0.8%、66 抽起每抽 +5 个百分点、80 抽必出6★(跨同类型池继承);
  6★ 命中后 **50% 当期干员 + 25% 往期两期限定干员平分 + 25% 名单内常驻平分**
  (名单 = GachaCharPoolContentTable:常驻 5 人 + 当期 + 前两期;复刻池无往期段);
  首个当期干员前本池累计第 120 抽必得**当期**干员(不跨期继承,到手即失效);
  每 10 抽必出 5★+;累计 30 次赠当期十连(基础概率、与保底互不影响、不计累计 →
  付费 = 有效抽数)、60 次赠下期十连券(券入全局状态 next_ten_tickets[pool_id],
  发券时绑定档期上下一个限定池 —— 官方口径为「下次特许寻访」,复刻/联合寻访
  不在此列,仅该池开局可兑换、不可转移;与 30 抽加急
  招募的赠送口径不同,它是**正常寻访口径、计入保底**;所有免费十连必须整抽,
  策略不可在免费段中断)。
  **抽卡策略**:`strategy(pool, g) -> bool` 以(当期卡池状态, 全局状态)决定本抽
  是否继续,`run_banner()` 按策略驱动;内置 `strategy_until_owned`(图鉴:拿齐
  即停)。各版本全勤免费抽数取自供给表 **gacha_count_pulls.py**(见下):
  `VERSION_FREE_PULLS` = 口径「零氪」逐版本四舍五入,`total_free_pulls(version)`
  为开服至该版的累计,报告中作全勤对照;`total_pass_pulls(version)` 为口径
  「大小月卡」的累计(= 零氪 + 表内「月卡」「大月卡」两类),概率图上与零氪线
  一并画出并标注与期望的差。版本列表不单列小版本号(1.5 下半的卡池、福利并入
  1.5)。`--plot` 另出逐版本「累计供给 ÷ 平铺期望」折线图
  `reports/gacha-supply-ratio.svg`(`supply_ratio_rows`:全图鉴模拟按版本边界
  取快照得各版本平铺期望,供给与参考线同式;`render_supply_ratio_chart`
  手写 SVG)。
  两套实现互相对拍:① `simulate()` 驱动 `pull()` 的规则直演(固定种子),
  ② 解析分布(逐抽概率表 + 首个UP首达 DP + 赠送十连并入;全图鉴抽数 = 单池
  分布卷积)。产物:`reports/gacha-analysis.md`(版本 UP 卡池安排含同池往期提升
  + 全图鉴所需付费抽数统计:期望 ~1110、P90 ~1280、上限 1680 = 14×120;联合/
  复刻池为重复获取机会不占主路径)。参考结论:单池当期干员首达期望 ~79.3 付费抽;
  按逐池顺序收集时「前两期同池提升」对全图鉴期望几乎无影响(顺路命中的往期
  干员均已拥有)。

- **gacha_count_pulls.py — 全勤资源供给表**(`enddata analysis gacha_pulls
  [--caliber 口径] [--include 类别,…] [--exclude 类别,…]`):逐版本 × 逐类别的
  **限定抽数**大表 `SUPPLY`(版本 → `VersionSupply`;数值 = 限定寻访可用抽数:玉 ÷
  500、源石 × 75 ÷ 500、凭证 1 张 = 1 抽;基础凭证进不了限定池,不录)。类别登记在
  类属性 `VersionSupply.CATEGORIES`(日常周常 / 通行证 / 常驻任务 / 限时任务 / 探索 /
  基建 / 邮件 / 杂项 / 信用商店 / 预热签到 / 特许凭证 / 当期凭证 / 未分项 / 月卡 /
  大月卡);录入值为数值即普通类别,为 `{名称: 限定抽}` 即任务组(条目名 =
  「组.名称」,如 常驻任务 {主线, 支线, 角色任务} / 限时任务 {活动}),不另设组
  登记表。构造 = `VersionSupply(days=版本天数, 类别=数值, 常驻任务={…}, …)`,月卡
  两类缺省按版本天数推算(小月卡 = 每日嵌晶玉 + 签到源石,大月卡 = 协议定制返还
  源石),显式传入则优先。**口径 = 类的方法**,`VersionSupply.CALIBERS` 按名索引:
  `f2p_pulls()` 零氪(所有 − 月卡 − 大月卡 − 信用商店)、`pass_pulls()` 大小月卡、
  `f2p_credit_pulls()` 零氪含信用商店、`total_pulls()` 所有、`permanent_pulls()`
  常驻任务、`limited_pulls()` 限时任务 —— 每种口径各写一个方法,新口径加一个方法
  并登记进 `CALIBERS` 即可;任意取舍用 `count(include, exclude)`(名字可写类别或
  「组.名称」),`included(caliber)` 反查某口径计入的条目。
  `count_pulls(VersionSupply.f2p_pulls)` 把某个口径方法套到全部版本。数据来源
  (主源 = B 站「莫要轻言旦古」版本末统计的统计表与逐项一图流;交叉核对一图流攒抽
  计算器 / 让你爱上学习 / 次元啾啾)与录入规则注明在表上方;新版本在 `SUPPLY` 加
  一个 `VersionSupply`,新类别在 `CATEGORIES` 加一个名字,新任务在任务组里加一项
  (录入与取舍名单都校验,未登记的名字直接报错)。`gacha.py` 的全勤对照取自本表。
  单元测试见 `tests/test_gacha_count_pulls.py`。

- **recipe_calc.py + solvers/ — 配方用料求解**(`enddata analysis recipe [ITEM] [QTY] [--have 物品,…] [--recipe 物品=配方ID …] [--solver z3] [--no-byproducts] [--json]`):
  给定最终产物与数量求解用料需求,直到采集类最初用料(无产出配方或
  obtainWays 非空的物品,如矿石/清水;附获取途径注记)或 `--have` 持有清单;
  数量全程 `Fraction` 精确计算并附向上取整,支持速率口径(如 `60/min`)。
  **求解器**:z3(SMT/LP 整图线性约束,默认且唯一)—— 每条产出配方一个
  ≥0 有理数变量(制造次数),每种物品一条净流量守恒等式(产出 − 消耗 −
  设施维持 = 净流量),多目标合并为一张约束网;目标函数 = 最少制造次数,
  `--recipe` 优先配方成本按 1/4 计(软偏好);`--no-byproducts` 为硬约束
  (非目标物品不允许净剩余,依赖副产物的路线不可行)。
  环与共享中间品天然可解(种子⇄作物自持、清水⇄水蒸气回收),无需展开
  启发;采集类资源允许外部供给,可制造且不可采集物品必须自产。
  口径:同组/同槽原料同时消耗(AND);拆解配方(dismantler_)不列为产出
  途径;副产物与产物同等地位计入产出(如精炼炉的污水),不做回收抵扣。
  **设施/环境维持**:转化机运行通入息壤系气体 6/min(FactoryTransmuterTable,
  按占用台数整台全额计入,整数台数向上取整,不满载也按整台 6/min,链路图画"维持"边);气体散布机按所需环境通入
  对应气体 6/min(FactoryVaporizerTable:惰气→稳定/水蒸气→湿润/酸气→酸性/
  息壤气→息壤)。
  产物:控制台分节(需求原料/产出含副产物/制造步骤/设备台数/环境需求/
  mermaid 链路图)与 `--json` 机器可读;链路图 = 流量建点 + 配方↔物品二部边 +
  单入单出物品节点收缩。求解器抽象为 `RecipeSolver` 基类 + `SOLVERS` 注册表
  (solvers/ 每实现一文件),新实现注册即可经 `--solver` 使用。
  正确性:抽样守恒不变量测试(目标净产=需求量、叶子=净缺口、副产物=净剩余);
  单元测试见 `tests/test_recipe_calc.py`(poetry run pytest)。

- **machine_map.py — 配方 → 机器映射 + 容量警告**(`enddata analysis machine [--solve FILE] [--alloc SPEC …] [--mpv N]`):
  按机器/设施维度组织配方清单(18 台机器的配方明细 + 手工/飞船伪设施),
  并做容量警告——供电与环境**只做算术校验,不求解**(电力/环境约束建模、
  机器数量上限是另行跟踪的待办,不改求解器)。与配方求解器联合使用:
  `recipe … --solve-out FILE` 产出平面解 SolveResult JSON、`--solve 文件或 -`
  (stdin)读回(取代旧版 recipe --json 的 to_dict 子集传输格式;进程内可
  直接以 SolveResult 构造 MachineMap 类),据此推导机器占用;默认速率
  口径,--total 切换有限总量。
  口径:占空比 = 速率(次/min)× 单次耗时(s) ÷ 60,需台数 =
  ceil(Σ占空比 ÷ 并发上限);反应池 5 槽、扩容反应池 8 槽可并发多条配方
  (玩家口径,源表无字段——buffers 是产出计数缓冲);不满速沿用求解器口径,
  功耗/维持/散布机覆盖按占用台数整台全额,不按占空比折减;一台散布机最多
  覆盖 4 台同环境设备(JamboChen 口径,--mpv 可调)——**散布机/热能池台数
  不做推导估算,以 --alloc 手动输入为准**,模块只报环境设备/功耗的需求事实,
  输入台数后校验覆盖与供电,不足即警告;热能池
  燃料口径供电(供给 = Σ fuel.power × 台数,powerProvide=150 不采用);
  机器功耗是 analysis 层对 sources/ 的唯一例外只读(FactoryBuildingTable,
  缺克隆降级「功耗未建模」,不硬编数值);燃料/环境气体/维持气体计入消耗侧。
  预分配 `--alloc 机器=配方:占空比[+…]`(一条=一台实例)/ 气体散布机=N /
  热能池=燃料[:N],与 --solve 占空比同域叠加;无输入时按 18 台各 1 台
  全量估算(只列需求不判不足)。
  产物:reports/machine-map.md(机器清单/配方明细/警告区)。
  单元测试见 `tests/test_machine_map.py`(poetry run pytest)。

原初版产线规划器(planner.py)因配方图环依赖处理有误已移除;
本目录的 recipe_calc.py + solvers/ 覆盖其中的「材料需求倒推」需求(见上,
z3 整图求解即线性规划路线);更进一步的产线规划(机时分配等)可在
Z3Solver 的目标函数上扩展(如最少设备台数/最少外部购买)。
