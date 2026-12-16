# 第二轮命题、实现与验证映射

证明页码以 [独立理论](theory/extensions.pdf) 为准。论文章节对应 [英文合稿](paper-round2/main.pdf)。代码路径基于仓库根目录。表中 Kotlin 入口位于 [extensions](method/src/main/kotlin/cmu/s3d/ltl/extensions/) 和 [macro](method/src/main/kotlin/cmu/s3d/ltl/macro/)，SMT 入口位于 [oracle](baselines/oracle/)。证据路径相对于新归档中的联合运行目录。每个命题的依据是证明及列出的假设。有限试验用于检验实现和发现反例。

| 命题与页码 | 前提与证明关键点 | 实现入口 | 正例、反例和证据 |
|---|---|---|---|
| 1. 作用域和类型降级，补充第 1 页引理 1，合稿第 2–3 页 | 域为全部真实可达 Neg。只在后件与绑定变量无关时分空域、非空域。类型检查先于简化 | ProblemCompiler.expression、primary、lower、compile，Spec._parse，Expanded.structural，extension_encoding.Encoding._custom | Q01、Q02、Q03、Q10、Q12 和 X01–06。r2 中的 analysis.json、diagnostic，graphs/comparison.json 逐图分离 sample 和 structure |
| 2. 计数闭包，补充第 2 页引理 2，合稿第 4 页 | 非负计数可先分段饱和再相加。计分保留至 B，guard 需 Neg 存在位，条件根需外层字母。空链与非空语义恒等链分开 | Problem.observation，CountObservation.prefix，FiberTable.build、replay，FiberCatalog，MacroDecisions.rootIs、model，AlloyDecisions.extra | Q08、Q13、Q15，RoundTwoTest.quotientMustObserveFirstAndThresholdEvenOnConstantSamples，ExtensionContractsTest 的全词 BFS；各轮 fibers.txt、Tags、query-*.als |
| 3a. 骨架与替换，补充第 3–4 页引理 3、4，合稿第 3–5 页 | 必需锚点、每个入端口一次、私有展开、同标签不同身份。按总入度超额界定共享一元节点。全局正规化用无限词等价，第二层仅在规范化样本上对所有孩子向量保真 | MacroConstraintPlan.anchorSlotBudget，MacroAlloyModelBuilder.buildCore，PreparedMacroData，LassoPositions.semanticFunctionKey，UnaryNormalizer.prefix，FinalSolutionVerifier.verify | B03/B05、C15、两个商开关、虚根非空。graphs/inputs.json、graphs/kotlin.json、r2 每轮解码及 assignment。可观察私有内部身份的任意关系不在片段内 |
| 3b. 强 Until 和局部决策，补充第 5 页引理 5、定理 6，合稿第 5 页 | 从无未来见证或距首见证的距离归纳，再按 DAG 归纳。足够位宽、完整目录和作用域下双向构造，规模只作上界 | MacroAlloyModelBuilder、MacroAssignmentDecoder、ConcreteLassoEvaluator、MatchedDecisions、OrderedEnumeration、ExactEncoding | 同一 AP 双端口、调换左右、前缀、永不见证与嵌套共享。v1/build.log、v1/until.log、until/、graphs/、r2-replay/decisions.json |
| 4. 静态覆盖，补充第 6 页定理 7，合稿第 3 页 | 只用无条件、互异、必需对象。取同标签下界最大值，跨标签求和。按端口计数给不等式。十进制饱和到 B+1，负上界保留 | BinaryBoundAnalyzer.derive，Search.run，独立 round2_audit.derive | B01 空域、B02 单轮、K04 去重、K05/K08/K09/K13 冲突、K10 大上界。analysis.json 与 bound-proof.json，random/*/*/feasible.jsonl |
| 5. 逐级最优及早停，补充第 7 页定理 8，合稿第 5–7 页 | 每级全 B 域精确阈值，先锁高优先级，末级最小规模。前缀达全部全局极值且规模不超过残余下界即可早停，端点优先。只保证一个见证 | solveFixedLex，Search.run，BinaryPlan.extreme、residual，round2_audit.local、check | K01、K02、K12 与 classic 对照。A06、C15、K03 防误停，B10 多轮无解。每轮 levels、queries.jsonl、bound-proof.json，audit.log 五项篡改 |
| 6. 增量等价，补充第 8 页定理 9，合稿第 6–7 页 | 上一轮精确已证。替换保持二元数，改善在新增区间。SAT 后空锁重证，UNSAT 回验旧图。Z3 永久 K0，轮次帧和探测帧分别弹出 | MacroSession.view，AlloyDecisions.solve，Fixed.probe、check、solve，Session.acquire，test_round2 | C15、K03、K11 改善，K14 继承。priorProof、originB、DELTA，faults/、sessions.log、interfaces.log、study/pairs.json。见 [接口研究](docs/incremental-study.md) |
| 7. 终止与复杂度，补充第 8 页 Cost，合稿第 7 页 | 有限 B、有限语法、完备 BFS，单调整数二分与有限端点。每轮初次决策可被 DELTA 替换，SMT 单探测至多 B 次 check。最坏情形可能无压缩 | FiberTable.build，Search.run，solveFixedLex，Round.dispatch，Session.stats，aggregate | B01 零次，K03 多次，K14 单次排除，B10 空前缀。events.jsonl、queries.jsonl、sessionStats、study/summary.json 和历史回算 audit.log |

## 读证书的顺序

先从原始 JSON 与 trace 重新解析，核对 AP 闭包、逐标签上下界和二元区间。逐轮核对目标方向、早停、前缀锁与严格更优一格的排除模型。对 DELTA 沿下降的 b 核对旧证明，回验 DAG 与绑定。最后把每条真实决策与独立重放对应。静态矛盾没有模型。超时和 UNKNOWN 即使已经有局部可行图也不具备全域证书。

独立枚举和原生固定图把输入语义与模型判定拆开检查。重放依赖实际求解器，不能把它解释为对任意 Alloy 输入的通用等价证明或独立可检的 SAT 证明轨迹。
