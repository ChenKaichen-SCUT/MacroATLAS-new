# G1–G9 首轮双向审读

本表以 theory/iterative/obligations.psv 的每个分离条件为起点。交叉索引用 paths.tsv 的 rule 和 functions.tsv 的 id 连接。前者保留原证明编号、前提依赖、生产与检查函数、消费点及失败分支，后者记录当前文件字节散列、参照行区间、当前行区间、调用者及返回/控制位置。调用者含间接回调、共享实现和 API 的保守集合。旧表只供找路径。当前逐项结论见 rules.tsv。所引运行均为受约束合成题或局部数学检查。

## G1 · P01

检查 split 与 inputs、scan 和两套声明环境。只切前五处、首宽、短行补零、长行先验、末状态自环。两个词法器逐个最长词并跳完整注释，UTF-8 前缀与 UTF-16 单元在补充字符处确实不同。两套递归下降分别保持结合力和分层左折叠，负包含必须读两个词，作用域末尾不会偷取 notin。比较右否定在旧实现读成 id 或报 atom，见 neg.old、diff.old、semantics.old。修复后相同原始字节及 JSON 全图、绑定与拒绝对照见 neg.new、diff.new、semantics.new。合取边界改变使同一固定图真假相反。

逐层检查 Types.visit 和 validate.infer 的域先后、所有者、全局头、参数元数、返回元数、空表最小元数、不可达臂。对于输入错误叠加，函数查找/参数个数、元数据与类型先后原本不同。read.old、class.old；修复见 read.new，遮蔽绑定 10→3、12/14→8。cross.old 揭示修复后仍有 130 个优先级和诊断组合问题，cross.new、cross.more 为相邻复核。非法 JSON、孤代理、重复键、四段、深度限额与计数不共用有限域类型。缺文件和错误信封分开。拒绝直通路径见 D，协议错误不能触发建模。

## G2 · P02–04

从 scopes、allocate 到 scope、allocation 独立计算，区分请求、有效、实际和 A。保留所有 AP、强制别名与注入，可选缺席不评分。逐 DAG 检查域、全图无环、可达掩码、闭包对角线、横跨入边、逆像、全称、依赖域、元组、子图和形参。以 root 为 F，增一不可达 F 使等式失效但成员不变。P04 只有无条件顶层硬合取及签名能生推断；没有逆用 reach，没有从软事实、有条件分支、Body/Holes 提升。互证、自证空域及路径非空反例见 points，签名与局部模板见 laws。PROFILE 仅按实际模板和源码审阅，数值实现 NUM 以有限证据表述。

## G3 · P05

逐 register、bindings、credit、measures、request 到独立 interpret 与图投影。活动按合法环境及分支相乘，预登记使无实例层仍在。points 中 12 个组件分别可查，minsome/maxsome 的 +1 和 −1 并未因总值零被省略，隐式 2 包含未达 F。U(x0,x0) 命中两角色、一个边对。实存端点与别名键对应，缺席不贡献。mech.final 中 ChoiceJson 为 [2,4]，AliasPair/Port 均为 [1,1]，零预算的 release、paper-cost、findAny 分别 UNSAT、[0]、空向量 SAT。软事实不穿越析取切分。

## G4 · P06–09

审查 analyze 与 directory 中每个可删除的标签分支，从根的头/全域唯一性到计数、定义、实参、激活、局部遮蔽及任意剩余位置。标签具体成员若未由完整父表达式吸收则逐点保持。保护取虚入边加两个角色的计数而非去重边。tile 的 heads/address 和 protect、regions、segmentation 分别保证入口及逐槽恢复。失去证明的局部位置保留原值；整词生成在去重前，空词不另占点，长度相同再分组。四开关实际宽度 3 的词数 (原,第一,第二) 为 (15,15,15)、(15,13,13)、(15,15,4)、(15,13,4)，见 mech.final 各词和 exterior。固定 classic 单改宽度、固定宽度单改 profile 也同值，所有 MultiAnchor 成本 3，A 为 G。Anchor 成本 1。laws 有头、频次、位置删除、同子共享、外界入边及两块同时替换的分离证据。不声称 MOORE 最粗。

## G5 · P08/P10

reachable_types 与 reference_types 分别由三种剩余前缀长度和压缩枚举导出。profile_action 与闭式字面量电路按当前、未来、常现区分，不凭当前具体取值共享门。points 有 41866 个无 X 和 9342 个含 X 词表的位置对照。长形状保留第一层字词。pulse 从底开始，operation 顺首次访问，SMT 强制未来右真；samples 以首访和左失败为准。laws 覆盖 4740 个 Until 位置、不同长度、前缀及归一化、嵌套 U 和 X。未以这些数代替 P08/P10 的无限时间推导。

## G6 · P09–10

从 skeleton 的固定 AP、绑定、活动前缀、显式双角色、无序 SMT 邻接与可选宏块到 recover 和图校验。ATLAS-B 只连更早的活跃前缀，SMT 明确检查目标活动且不许正闭包回到自身，宏边不能进入段中间。门按符号字面量构造，断言保留全部观察，顶层真值裁掉的门有唯一扩展。四位带符号数与无界收益分离。points 的手写乘积先生成原图集，再独立穷举电路赋值、检查所有幸存赋值的实际图与每一个锁、阈值、严格切片位。1 槽三种表示各 4 图，2 槽双方各 40 图，17024 个赋值，3072 个有符号比较，15000 个多重集阈值位。模型重建共享 construct 和门，故 MODEL 保留 TRUST。

## G7 · P11–12

审查 binaryReach≤b、ceiling 与分配的区别，未查范围只靠残余下界，其他优先级取保守上包络。锁有已达端点，DELTA 对整段而非仅新末点取第一差异。mech.final 的 gap 高低目标互斥，b=0,1,2 手算 [0,1,1]、[1,0,1]、[1,0,1]。三种完整策略相同，步长二改善，一步改善后继承，另有小界安全早停。first-sat 的 3 失败 4 成功，期望字符串为另一个被商去的并列公式，单独扫描命中。目录身份故障、第二轮首调用中断、文本扫描中断和两种容量注入均未排除。旧 Robot 仅沿用容量限制，没运行。

## G8 · P13

从外委托、目录、原始字节、解析、模型、事件到终态反查。缺合成信封的语法拒绝、目录内请求自证、可变直方图、空映射轮、时序不可能和伪成功重放见 read.old、faults.baseline、transport.old，对应修复为 read.new、faults.new、transport.fixed。正图逐调用复算，覆盖按主循环计，外部选项不由来宾提供。旧控制只复用小型变异，见 old-controls。反向撤销见 reversal。不得把有条件的排除或期望字符串扫描算作源穷举。

## G9 · P13–14

核对 ReleaseEntry.dispatch 三个入口、SMT shim 和 solve_extensions.main 的模式选择、超时单位、矛盾重复值、输出保护、L4 未标版本路径。Java 每次新世界，SMT 新或空父帧压栈，Tiny 原图；各自无回退。校验指令帧、赋值与计量后才发布。旧版伪造异常带 UNSAT、残缺字段双终态、末轮计费遗漏、空层延迟、假值选项、半行和清理失败的证据同上。清理修复第一次在模拟构造器处覆盖 UNKNOWN，见 transport.new 与 resume.md，借入对象按能力处置后 transport.fixed 通过。新增正费用超过真实区间也会被拒绝，见 duration.old/new 与 mech.final。异常、容量和未完成状态不保证答案。保留 ENTRY、INVOKE、UNCERTAIN 的有限验证和 TOTAL 的显式信任前提。

## A1 之后的 P13 复核

首轮内包络与合计虽有必要性，却不能证明跨轮可以同时放置。补充 I 后在 certificate.schedule 中检查全局安排及最短总跨度，当前新增 8 个函数，共 261 个。见 A1.md、overlap.old/new、receipt 和 reversal3。原所有执行规则的等级保持不变。
