# 第三轮证明、实现与证据对应

独立补充见 [TeX](theory/extensions.tex) 与 [PDF](theory/extensions.pdf)，英文方法见 [源文件](theory/manuscript-extension.tex) 与 [合稿](paper-round3/main.pdf)。第二轮的 [原映射](theory/round2/proof-map.md) 按该轮版本解释。Kotlin 路径从 [ltl](method/src/main/kotlin/cmu/s3d/ltl/) 开始。独立实现见 [oracle](baselines/oracle/)。证据以第三轮证据包的 joint-02 为根。表中标签是稳定的 LaTeX 引用键。

| 补充页、类型与标签 | 英文合稿 | 实现与证明要点 | 用于检验的有限证据 |
|---|---|---|---|
| 1–2，引理 1 A，binding | §3.1，定理 2 | ProblemCompiler.lex、expression、primary、quantified 与 Spec._parse。对消费区间归纳，先消歧再降级。内层绑定按身份消除，分组保留外层合取 | templates/comparison.json 的 forms 系列，new/TZ 的 T01–T04、T30–32 与 Z |
| 2，引理 2 B，scope | 引理 1 | Domain、Trigger、Clause、ProblemCompiler.lower，Python 的 when。空域真，非空域任选绑定取得独立后件，反向逐项合取 | new/P、T09–T11、T23–T24，rejected.json |
| 3–4，引理 3 C，atoms | 定理 2 | Expanded、ProductConstraintAutomaton、extension_verify。按身份和端口判断邻接，子树集并归纳。固定形状确保孔域非空。Weakening 的外层绑定不可丢。Robot 是输入适配 | templates、graphs、[19 条规则与适配](docs/constraint-coverage.md) |
| 4，定理 4 D，source | 定理 2 | 对成功类型检查的整棵树双向归纳，证明每层目标按同一集合打分。保留项缺失得零，计数按对象，最终最小规模 | new/graphs、entry3、project、R2 的 C 组 |
| 5，引理 5，caps | §4.2 | Problem.observation、FiberKey、FiberTable。截断加法在共同前缀与不交对象求和下闭合。虚根与内部边都能激活。目标上限 B | build.log 的三组 deletion，G、T08、T27 |
| 6，引理 6，slots | 引理 4 | macro/kernel、MacroDecisions。每个未保留对象唯一入端口。保护终端、共享一元节点与所有二元锚点。虚端口与有序边分别计费 | JVM MacroSemanticsTests、T28、ports |
| 7，引理 7，fibers | 引理 5 | UnaryNormalizer、FiberTable、MacroCompilationContext。全局动作针对所有无限词。第二层只对该请求的规范化套索形状上所有输入向量。保持结构、前置优先级与二元数，代价不增 | G、T 开关商，RoundThreeTest 枚举 1,365 个词 |
| 8，引理 8，until | 定理 6 | 有序 Until，递推加可达右见证。按到首见证距离、再按 DAG 拓扑归纳唯一性 | until.log、StrongUntilTest、T16、T26 |
| 8，定理 9，local | §5.1、定理 7 | MacroDecisions、AlloyDecisions、MatchedDecisions。展开与收缩分别赋值 Carrier、Tags、状态和端口。只保证前置锁、方向阈值和最终规模上界 | random3、entry3、new/replay-* |
| 9，定理 10，coverage | 引理 3 | BinaryBoundAnalyzer 与 round2_audit.derive。去重 AP，单标签取最大下界、跨标签求和。端口不等式推出叶数限制。非空区间不保证可行 | source-checks.json、rejected.json、random3、audit.log |
| 10，定理 11，stop | §5.1–5.2 | 各层整数阈值单调，先前优先级锁定。高层全达到乐观极值，且当前规模不大于未见下界时才早停 | B、K、C、T26 的轮次与 bound-proof.json |
| 11，定理 12，reuse | §5.3–5.4 | MacroSession、ExtensionSolver、extensions.Session 和 Fixed。已证优的旧域排除旧二元数上的严格改善。DELTA UNSAT 回溯复核，SAT 清锁重求，未知中断。SMT 常驻部分与轮次、查询两栈隔离 | study/summary.json、entry.log、faults、r2-replay |
| 12，定理 13，endtoend | 定理 7 | 从原始有界域到完整覆盖。若最优见证能进一步缩短，展开即构成更优原图，矛盾。未要求保留每个最优图和任意精确大小 | 四引擎、独立有序图表及阈值重放 |

证明需要非空根可达的有限有类型 DAG、完整目录、总状态转移、足够的整数和对象作用域、精确终止的决定过程。fixed 仅证明给定前缀。样本商不提供其他样本上的替换保证。求解器异常、超时、未知与解码失败均不能证明无解或最优。固定图检查能发现源语义错误，模型重放能发现后端结论不一致，两者均不能代替一般证明。
