# 第三轮语法与模板审计

本轮以根可达、非空、有限且有序的语法 DAG 为对象域。每个 AP 至多一个对象。算子的标签和孩子相同也允许是不同对象。两个端口允许重复，除非明确禁止。硬名字按类型单射绑定，软端点缺失得零。[机器清单](constraint-coverage.json) 将每一条规则的原始文本、词法范围、绑定树、等价编码、观察、剪枝条件、正反图与判定放在一起。完整图见 `nativeInputs`，只读候选见 `originalInventory`，列出全部 138 条原始摘要和编译结果。原始图、原始约束及声明分别可从证据中的 `templates/inputs.json`、同名 trace 和 als 重建。

## 可接受片段

```text
Program    ::= (Declaration | Fact)*
Fact       ::= "fact" "{" Formula* "}"
Formula    ::= Primary (("and" | "&&") Primary)*
Primary    ::= "(" Formula ")" | "all" Binder ":" Domain "|" Formula
             | Atom | FixedProfile
Domain     ::= DAGNode | DAGNode - Literal | Literal | EnabledOp
EnabledOp  ::= Neg | X | F | G | And | Or | Imply | Until
Closed     ::= root in EnabledOp
             | #(EnabledOp & childrenAndSelfOf[root]) Cmp Nat
Cmp        ::= = | < | > | <= | >=
```

声明、完整模板和有序目标沿用 schema 1。竖线后读到当前层最大显式合取，括号结束本层。块内相邻的下一式归外层，换行和注释本身不截断表达式。按词法作用域给每次绑定分配独立编号，以去除首尾空白的约束段为基准保存半开区间。Kotlin 编号从 0 开始，Python 从 1 开始。比较绑定身份与区间，编号不跨实现共享。已有无 fact 接口仍可解析。

量词可只含闭合测试，也可同时含域匹配的依赖谓词。后件逐条编成“域非空蕴涵测试”。全域含根，Literal 至少含一个终端。无算子当且仅当实际根为 AP。单一标签只统计活跃锚点和真实私链。后件恒假时必须排除激活图。仅无条件根或计数以及硬可达关系可进入必要界。超出 B 的十进制阈值在比较前限至 B+1，避免位宽溢出。所有标签先核验是否启用。

## 硬约束与适配器

下表每个固定图前缀在 `templates/comparison.json` 中有正反两行，记录真实结构、独立样本真值和完整向量。具体原式和编号以 JSON 为准。表中 E 是左右端口并集，E+ 是严格后代，E* 含起点。

| 规则或族 | 可见关系、触发与观察 | 固定图前缀或测试 |
|---|---|---|
| ROOT_LABEL、ROOT | 标签看虚根首字母或空链目标。身份要求空虚根链并命中保护槽 | label、identity、P1、P2 |
| REACH、BELOW、DIRECT | E*、E+、指定端口和空链分别检查。硬 AP 去重，软 AP 不进入叶下界 | reach、below、ports、private |
| NO_REUSE、NO_REUSE_OP、DISTINCT | 逆 E 的不同父数。后一单父规则豁免 AP。共享私链末端各造一个父。空虚端口无父。左右端口不同独立检查 | oneParent、operatorParent、virtual、distinct、T28 |
| NNF、PROP | Neg 的直接孩子是 AP，只约束出现的 Neg。允许 Until。命题标签限 AP、Neg、And、Or、Imply | nnf、prop、T12、T13 |
| CNF、DNF | 布尔字母表去掉 Imply，加 NNF。逐层禁止 Or 下有 And 或反向禁止。Or 与 And 域都可空 | cnf、dnf、T19–T22 |
| GLOBAL_PROP、OUTER、RESPONSE | G 子树为命题，或 G、Imply、F 三层外形。仅 RESPONSE 要求两个洞都为命题。后件简化依赖完整无条件外形 | global、outer、response |
| DISJOINT_AP、Peterson | 根闭包非空。向上并字面量集合，逐分支取交。重复 AP 要求只计一次 | peterson、forms-pet |
| Voting | 注释掉 NNF 后独立 G 根仍有效。量词内 G 根仅在 Neg 非空时有效 | voting、votingNNF、votingScoped、label |
| Robot RA、RR | 要求准确匹配原边集合、无条件 And 根、算子单父与端口相异，RR 还要求 NNF。只把相应修复源映射为可缺失身份，其他事实保留 | RA、RR 各 active、absent、repeated、extra，negative-profiles |
| WEAK_A、WEAK_C | G0 固定连接 Imply0。依赖量词在该绑定内判断左右 CNF 与 DNF。左右各允许指定的析取，后者还要求 And0 在右子图并同时连接 x1 和 x2 | weak、renamed、weak-alt、weak-right、weak-and-id |
| COUNT | 五种关系使用饱和计数，条件标签至少保留存在位，计数目标保留到 B。条件自身不提供全局下界 | count 系列、G3C1/2、T23–T27、Extensions 十进制测试 |
| maxsome 与 JSON 目标 | 按层对整条记录去重。pair 忽略端口，C/L/R 保序，缺失端点为零。最后且仅一次 min-size | ports、RA、RR、C15、T08、T26、ExtensionContractsTest |

原生硬事实在精确固定对象域、闭包、端口、根和身份后直接判定。Robot 两个适配轮廓另行给出活跃身份声明与去掉软项的硬图，缺失身份没有原生单例存在要求。每行均保留原文和适配文本。软项目由独立评分器求值，最佳向量还需枚举或阈值排除。Weakening 只识别完整的嵌套关系与指定边界式。当析取后再出现显式合取时，要求先把整个析取分组。一般析取、任意依赖嵌套、捕获保留名称、不完整布尔或响应轮廓、未知关系均不在支持片段。禁用标签、未声明硬引用、冲突的旧端口、JSON 与旧目标混用、悬空连接符或缺括号均按输入错误诊断。

## 路径盘点

| 符号与入口 | 处理及核对 |
|---|---|
| ProblemCompiler 的 pattern、fragment、weak、program 和 Spec 的词法器、模板、_references | 先建树再降级。模板只消费完整依赖子式。单独记录绑定来源、类型、激活原因。forms 组覆盖合取顺序、重复、改名、注释、独立 fact、外层括号与相邻式。orderedFacts 和 swappedFacts 检验交换 |
| .guard、guards.isEmpty、guard_root_kind、guard_count | 旧布尔入口改为 Domain 和 Trigger 或 when。通用代码不再写死 Neg。仍保留 NNF 的 Neg 专属语义。BinaryBoundAnalyzer 和 round2_audit 仅接受无条件必要项 |
| NO_REUSE_OP、tree_ops、fixedLegacy | 依赖规则始终按其域判断，条件后件保持独立。带条件的组合交给扩展路径。旧轮廓在无损匹配时仍可使用原实现 |
| observedCounts、FiberKey、FiberTable、MacroCompilationContext | 保持通用键和样本动作分组，在 Problem 注入存在位、词首与阈值。两层均保留空链与状态。RoundThreeTest 独立删坐标并证明冲突 |
| MacroDecisions、MatchedDecisions、AlloyDecisions、Expanded | 分别从真实宏标签、显式可达对象和展开图求触发。Tiny 直接枚举并验证。无静默回退 |
| extension_encoding、extension_verify、structural_only | SMT 对真实拓扑位置求和，另按具体 DAG 检查。仅固定图样本对照临时清空结构规则，完整结构和目标另行验证 |
| JSON 四引擎、CLIKt、ExperimentMain、Rq1TinyMain、emit-scope | 三批外部矩阵，entry 与 entry3 的固定 b、guided 及导出模型。检查 status、目标、回退标志、证书和实际判定次数 |
| Session.acquire、Fixed、MacroSession | 同请求内复用永久约束，轮次与锁分栈，跨请求拒绝。故障和从大到小再增长均有独立日志 |

映射由 Rule 枚举实际提取并与覆盖集核对。19 个规则之外的声明、完整模板片段、软目标与错误分支分别如上。无法归类的已接受规则为空。未识别的新语法不会自动成为硬约束或优化目标。
