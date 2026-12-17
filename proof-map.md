# Round 6 · Release semantics and private-chain audit

[Review and scope](VALIDATION-ROUND6.md) · [Reproduce](spec/round6/reproduce.md) · [Rules](spec/round6/review.tsv) · [Function index](spec/round6/functions.tsv) · [Paper](paper-round6/main.pdf) · [Proof](theory/round6/extensions.pdf) · [Evidence](artifacts/round6/)

Use explicit `--semantics atlas-release` or `--semantics atlas-paper-cost`. The macro default is `--block-width narrow --time-circuit classic`. The enhanced width and profile circuit are independent opt-ins. The R6 verifier requires external inputs and distinguishes internal checks from those including the original options. Use the pinned [R5 release](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/1b359370842d1c8cb75c02d4938c708c59de64b4) for its historical commands and records.

# Round five proof and implementation index

Read the [source grammar](spec/round5/language.md) and [mathematical semantics](spec/round5/semantics.md) before the [stand-alone English proof](theory/round5/extensions.pdf). The [obligations](spec/round5/obligations.tsv) and [implementation map](spec/round5/implementation.tsv) join on the rule column. Every row has a consumer, dependencies, a distinguishing case, a treatment of uncertainty and named production and checking functions. The [dependency table](spec/round5/dependencies.md) explains what survives of T01–T14. The [review](spec/round5/review.md) and the [EQ revisit](spec/round5/collision/before.json) record why temporal equivalence alone cannot justify a deletion.

| Statement | Claim at the stated boundary | Executed evidence in joint-05 |
|---|---|---|
| P01 | Unique lexical binding, spans and graph types | native.log, edge.log, release/pairs and bad inputs |
| P02 | Filling a scope, choosing a root, allocating identities and projecting reach | native pre-SAT tables, B0/B1, E1, R0, S07–S12, inventory |
| P03 | Structural induction over arbitrary nesting and function environments | fixed.json, cross.json, S13–S16 under release |
| P04 | Only grounded nonemptiness and reached lower bounds may reduce a domain | G0/G1, S13/S14, cases with isolated literals, bounds.json |
| P05 | Tuple sets, hard activation, signed levels, Boolean credits, ranks and orders | M0/M1, ports, rank-a–d, dense, grades.log and the OpenWBO probe |
| P06 | All label consumers covered or explicitly retained | observation-plan.json, equality, neq, eq-guard, eq-outside |
| P07 | Complete blocks before deletion, first-layer substitution | macro, frequency, representative-proof.json |
| P08 | Whole-vector sample action, all entry times, simultaneous replacement | word1–5, shape9 and both switches |
| P09 | Addressable boundaries and interleaving of reached and external components | hybrid, adjacency, u-block, S07–S10, explicit-regions.json |
| P10 | Bidirectional decision equivalence, including strong Until | ordered witness queries and independent simultaneous equations, until-prefix and nested |
| P11 | Nested domains and one optimistic vector for every unseen suffix | stop, isolate, fixed across all engines, adaptive and full |
| P12 | Feasibility, thresholds, locks, DELTA and scope isolation | improve, inherit, empty-prefix, S04/S05, incremental and expected operations |
| P13 | Separate proof of source, witness, complete command and answer | verified.jsonl, replay.jsonl, mutations, recompiled.json and legacy-attacks |
| P14 | Final-domain optimum or exclusion conditional on exact decisions | independent.json, release/cross.json and previous/certificates |

The trusted grounding programs are identified in [coverage](spec/round5/coverage.md). The independent graph interpreter does not use any of them. It verifies semantic values and all requested microdomain optima directly. The certificate checker uses the grounded schema as a whitelist and a second serialisation procedure. This architecture detects changes to submitted commands. Errors shared by the schema remain a risk outside the finite independent checks. A ledger alone is never a proof of UNSAT.

The R5 packing rule avoids the older single-root cardinality argument. It assigns one position per actual operator, including each member of a private block. A width of four limits one block only. Arbitrary legal lengths split at successive heads. The graph budget controls the number of positions. A position outside the root cone may point to any exposed member, so CONTEXT is disabled. HEIGHT is the interval-fit test. Unrecognised incidence uses width one. There is no instance-side obligation to prove closure.

The following older entries refer to the versions stated in their headings.

# Round four proof and implementation index

The [independent statements and proofs](theory/round4/extensions.tex) use the [source definition](spec/round4/language.md). The [implementation ledger](spec/round4/implementation.csv) instantiates every row of the original [proof obligations](spec/round4/obligations.csv) with the actual functions, invariant, independent procedure and both test directions. The [reverse map](spec/round4/reviewed-files.json) binds reviewed branches and template literals to those theorem groups. scripts/round4_map.py compares both inventories, enums, enabled domains, adapters, theorem identifiers and code digests. A change requires a fresh review. A matching digest is an identity check only. Evidence paths start at the joint run.

Kotlin paths start in method/src/main/kotlin/cmu/s3d/ltl, except MatchedDecisions in baselines/atlas_b. Python paths start in baselines/oracle or scripts. The verifier functions below are local to verify_source_certificate.py. The historical round-three table remains below and refers exclusively to its own snapshot.

## T01

Each interval has a unique lexical environment. JVM UTF-16 and Python scalar coordinates convert to byte positions in the original input.

The rules PARSE, TYPE, LEX, SPANS, GROUP, BINDER, DECLARE, ENVELOPE, ROLES, LASSO run through ProblemCompiler.lex/program/quantified + Spec._parse and ProblemCompiler.read/compile + Spec._references. Check with scan trace check_syntax. The positive controls include alpha2 finite. The distinguishing cases include badCapture badUnicode badLoop. See study/run.

## T02

Hard references are typed, bindings injective and pair items distinct from ordered port items. The two documented Robot adapters alone demote names.

The rules ROOT_LABEL, ROOT, REACH, BELOW, DIRECT, DISTINCT, NO_REUSE, NO_REUSE_OP, DISJOINT_AP, COUNT, NNF, PROP, CNF, DNF, GLOBAL_PROP, OUTER, RESPONSE, WEAK_A, WEAK_C, ROBOT, PAIR, PORT, GOALS, PATH_L, PATH_LR, BOOL, OR_EXCLUDE, AND_EXCLUDE, LINK, W_DESC, W_NEG, W_LEFT, W_RIGHT, W_LHS, W_RHS, W_AND, W_EDGES, RA, RR, OPTIONAL, LEGACY, MIN_COUNT, MAX_COUNT, SIZE run through ProblemCompiler.lower/goals + Spec._parse/_goals and Expanded.accepts/hit + MatchedDecisions.rule/hit + extension_verify.verify. Check with evaluate translation. The positive controls include names protected legacy profiles. The distinguishing cases include D11/D12 swapped ports. See legacy/templates.

## T03

The closed and dependent portions have independent obligations. Empty domains discharge the former by implication and the latter by universal truth.

The rules SCOPE, ALL, LITERAL, ROOT_CLOSURE, NON_LITERAL, LABEL run through ProblemCompiler.lower + Spec._parse and Problem.guards + MacroDecisions.present + Encoding._custom. Check with evidence translation. The positive controls include alpha0 P1. The distinguishing cases include move P2. See study/run.

## T04

Left and LL existence determine activation. The inclusive union still needs LRL. Path subset accepts an absent endpoint.

The rules GLOBAL_PROP, OUTER, RESPONSE, GLOBAL_BODY, RESPONSE_HOLES run through SubtreeObserver.step + Spec._parse and MacroDecisions.member + MatchedDecisions.present + Expanded.subtree + Encoding._custom. Check with obs evaluate explicit. The positive controls include R01 RH1 dependent1. The distinguishing cases include R02 D07/D08 ignore-LRL. See r4/graphs.

## T05

All premises are strictly earlier and have request scope. Reachability propagates only from required endpoints.

The rules BASE, PATH, CLOSURE, SOURCE, SEED, EDGE, EXIST, LEFT, HOLES, ENDPOINT, ROOT_TYPE run through Proof.deriveFacts + Spec._derive and Problem.requiredTest + BinaryBoundAnalyzer.derive. Check with closure. The positive controls include chain path seeded cycle1. The distinguishing cases include unseeded cycle0 foreign-root. See study/run.

## T06

An unproved guard remains dynamic. Arithmetic clipping uses B only for budgeted candidates. Conservative old flat plans can omit lifted bounds.

The rules LIFT, FALSE, CONFLICT, CLIP, FOLD run through Clause.constant + Proof.deriveFacts + Spec._derive and BinaryBoundAnalyzer.derive + OrderedEnumeration.generate + MacroDecisions.model. Check with constant closure bounds. The positive controls include OK1 L07. The distinguishing cases include GB1 L01 cycle-3. See r4/run.

## T07

A typed plan reaches the selected backend. Only a fully recognized outer profile can take the equivalent fixed legacy path. ExperimentMain preserves typed analysis beside metadata.

The rules PAIR, PORT, GOALS, IR, ASSEMBLE, ROUTE, EXPORT run through RecognizedConstraintAnalyzer.compile/analyze/fixedLegacy + LegacyBridge.solve/model and ExtensionMain.solve + CLI + ExperimentMain + solve_extensions.main. Check with command translation. The positive controls include GB2 auto/force and model exports. The distinguishing cases include entry rejects and badProfile. See study/entries.

## T08

Preserve acceptance and each queried output during two-sided refinement. Only the state after the virtual word determines the actual root.

The rules OUTPUT, MINIMIZE, PRODUCT, COLOR, REGISTRY run through SubtreeObserver.step/output + ProductConstraintAutomaton and MinimizedConstraintAutomaton + MacroDecisions.model. Check with obs machine. The positive controls include R03 alpha0. The distinguishing cases include activation and virtual-root. See attacks/attacks.json.

## T09

The full key separates emptiness, endpoint states, requested head and thresholds. Only temporal action changes in the sample key. Both representatives are shortest.

The rules QUOTIENT1, QUOTIENT2, CAP, HEAD, EMPTY, PREFIX, CANONICAL, SHAPE run through UnaryNormalizer + FiberTable + CountObservation and MacroCompilationContext + MacroSession.view + MacroDecisions.model. Check with catalog sample_shapes caps. The positive controls include R01 protected. The distinguishing cases include R02 saturation first-layer second-layer. See attacks/attacks.json.

## T10

Each binary including Until is ordered. Unshared interiors belong to one port. Only proved height and ancestor bounds filter the registry. Unit and tag constraints charge objects once.

The rules DAG, UNTIL, MODEL, PROTECT, SLOTS, CARRIER, TAGS, EXPAND, EXPLICIT, SMT, TINY, HEIGHT, CONTEXT run through Problem.instantiate + MacroAlloyModelBuilder.buildCore and MacroDecisions.decode + MacroDagExpander + OrderedEnumeration.solve + MatchedDecisions + Encoding._custom. Check with machine explicit evaluate witness. The positive controls include names private legacy response. The distinguishing cases include D12 private-length shared-twice. See certificates/records.json.

## T11

Integer scopes cover lock values, carriers and scores. Intersections require their source proofs and exclude no feasible prefix.

The rules MODEL, BOUNDS, LOCKS, LEAVES, LOWER, UPPER, STRICT, STATIC, WIDTH run through BinaryBoundAnalyzer.derive + AlloyDecisions.decisionModel and Search.run + AlloyDecisions.decide. Check with bounds decision. The positive controls include OK1 K02. The distinguishing cases include OK2 B01 false-static. See certificates/records.json.

## T12

Locks fix precisely earlier levels. Full reoptimization follows improvement, inheritance needs a negative delta and the preceding proof. Incremental SMT uses scoped checks.

The rules LOCKS, STOP, DELTA, FIXED, ADAPTIVE, GUIDED, EXTREME, RESIDUAL, INHERIT, CATALOG, STACK run through Search.run/solveFixedLex + extensions.optimize and Round.dispatch + MacroSession.view + extensions.acquire/check/probe. Check with search optimize. The positive controls include M04 L08 inherit. The distinguishing cases include unknown-inherit released-lock ownership. See study/run.

## T13

Each accepted result matches bytes, derived source facts, concrete witnesses and ordered journals. Proof checking, finite enumeration and model replay give separate judgments.

The rules CERT, FAILURE, TRACEABILITY, MODEL_BIND, ACCOUNT, DECODE, REPLAY run through Round.dispatch + solve_extensions.main + source_proof.publish and verify_source_certificate.verify + round4_audit.independent. Check with verify search command witness. The positive controls include GB2 RH2. The distinguishing cases include trace-bytes model missing-round. See certificates/summary.json.

## T14

The end-to-end conclusion assumes finite exact decisions and sufficient resources. Incomplete decisions yield no optimality claim.

The rules TOTAL run through ProblemCompiler.compile + Search.run + extensions.solve and MacroDecisions + MatchedDecisions + OrderedEnumeration + SMT. Check with verify enumerate optimum. The positive controls include R10 M04 OK1. The distinguishing cases include M01 OK2 failure injections. See certificates/summary.json.

## Retained components

The lexical rewrite keeps the entry points of ProblemCompiler and Spec. The former blanket ARG and HOLES cases are split in lower, deriveFacts, SubtreeObserver and _custom. The legacy ScopedTests route is selected by Problem.scopedTests. Full old profile assertions remain in round3_graphs. The original ATLAS baseline stays outside these decisions. Existing AutoDomainSafety, the dispatcher and the concrete final verifier use the typed extension when present. Core kernel, unary temporal normalization, lasso classification, lock optimization and SMT stack operations use unchanged proofs about their interfaces. A changed predicate is checked at the compiled transition or graph boundary. Old round2_audit and round3_audit retain their original limited role. They provide compatibility evidence only. See the direct entry and emitted model records, the extra guided route checks and each journal in the archive.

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
