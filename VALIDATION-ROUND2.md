# MacroATLAS 第二轮联合验收

本轮在 MacroATLAS-new 的工作树中实施，基线为 `8623b6e08e282ad3b1015869ca448da58dd4abcd`。2026 年 12 月 16 日的联合运行通过全部八项门槛。结果清单见 [acceptance-round2.json](acceptance-round2.json)。本文中的联合证据路径均相对于证据包内的 `joint-01/`，旧版回算单独标识。验收时先在本地归档，随后按用户要求发布[实现快照和验证证据](artifacts/round2/README.md)。没有运行 623 例性能实验。

## 验收矩阵

| 门槛 | 判定 | 实测依据 | 证据 |
|---|---|---|---|
| R0 冻结 | PASS | 初始工作树干净。源文件 199 项、依赖、数据、历史稿和两套外部包前后相同 | joint.json、before/after-source.json、before/after-frozen.json、runtime-before/after.json、frozen-win-after.json |
| R1 解析 | PASS | Q01–Q16 均按范围求解。X01/02/03/06 为 INVALID_INPUT，X04/05 为 UNSUPPORTED。Macro 和 SMT 均零调用拒绝。旧模板回归通过 | r2/ 每次 analysis.json 或 diagnostic、v1/project/summary.json |
| R2 计量 | PASS | 两批共 568 次适配器运行逐轮对账。重算旧日志，故障注入与真实短超时无假证书 | audit.log、v1-metrics.json、faults/、v1/project/boundaries/ |
| R3 区间和停止 | PASS | 167 份有效 guided 证书从原请求重建。删除必需 AP、重复共享端点、篡改 F 上界、优先级值、最终 b 均被拒绝 | audit.log、r2/**/bound-proof.json、reference.log |
| R4 原生语义 | PASS | 原生 Alloy 固定 58 图，另加 12 个二元和共享对照、15 个变形图。Kotlin、Python 分别解释结构和样本，85 图零差异 | native/graphs.json、graphs/comparison.json、graphs/raw.log |
| R5 复用 | PASS | 四种 Macro 配置、停止规则、增量 Z3 的逐轮比较一致。跨轮会话、回缩、异常恢复和请求隔离均通过 | study/、sessions.log、interfaces.log、v1/build.log、faults/ |
| R6 回归与差分 | PASS | 133 项 JVM、23 项 Python、12 例四路 Until。原版 241/241，新版 327/327，分别 verify 全过，2,189 个实际决策重放零差异 | v1/*.log、r2-run.log、r2-verify.log、r2-replay/decisions.json、random/results.json |
| R7 理论与合稿 | PASS | 独立理论 8 页，英文合稿 17 页。单一方法源、可重建，生成源校验通过。逐页检查公式、伪代码、示例和图表 | pdf/、render/、pdf-review.md、[证明映射](proof-map.md) |

32 个联合步骤的命令、cwd、计时和退出码存放在 commands/*.json，均为 0。原版验证还保留 v1/{build,python,until,project,run,verify}.json。故障测试的内部非零退出和预期拒绝由相应测试判定。

## 实现与正确性

- **作用域与商。** Kotlin 的 ProblemCompiler 及独立 Python Spec 分别构建作用域、解析绑定、验证类型。只把与绑定变量无关的根或计数后件降为 Neg 非空时生效。两个商都观察真实计数所需的阈值、Neg 存在位和有条件的最外层算子。ATLAS-B 在 reach 上计数，Tiny 的提前过滤只看无条件硬计数。Expanded 与 Python 从展开 DAG 独立核验。原文位置见命题 1 的正反例。
- **搜索。** BinaryBoundAnalyzer 对同一标签取计数、必需名字数量和根身份要求的最大下界。沿硬关系去重必需 AP。叶子、一元和二元下界分别记作 L、U* 和 D*。按端口计边给出 k ≥ L−1，故从 max(D*,L−1) 开始，到 min(K0,B−L−U*,二元标签上界和) 结束。出现冲突保留负上界并给静态无解证书。每轮求完整 D_b，所有高优先级都达到独立乐观界且规模 ≤ b+1+L+U* 时方可提前停止，端点优先。旧 adaptive、full、fixed 分别保留原序列、原始完整上界和受限语义。
- **证明复用。** MacroSession 只保存请求内的准备对象。每轮重新建立槽和解码视图。DELTA 同时要求新增二元数与严格字典序改善，包含末级规模。SAT 解只作为新起点，清空锁后重证。UNSAT 引用上轮证明并重新检查旧图。Z3 用 K0 构造永久公式，按规模保留实例，在轮次和阈值两个作用域中分别加入限制。Macro 没有跨轮持久化底层 SAT4J 会话。
- **可信边界。** 搜索保留最优向量和至少一个具体见证。证明要求足够位宽、完整 BFS、充足槽位、受支持的语法和精确返回的判定后端。第二层只对当前规范化样本安全。模型重放验证发出的判定，原生固定图检验输入翻译。两者均不推出对任意 Alloy 的语义等价。数学论证见 [独立理论](theory/extensions.pdf) 和 [英文合稿第 2–5 节](paper-round2/main.pdf)。

## 可复核实例

下表使用本轮 `r2/<编号>_macro_guided_on_both_enhanced/`。最后两列是实际决策次数和毫秒，端到端包括进程启动。静态排除也有输入和启动成本。

| 输入 | 区间 | b 与结果 | 最终证书 | 调用 | 轮次累计 / 端到端 |
|---|---|---|---|---:|---:|
| Q01 | [0,0] | 0 得 [1] | GUIDED_EXHAUSTED | 1 | 1141 / 1855 |
| Q02 | [0,−1] | 无轮次，UNSAT | STATIC_UNSAT | 0 | 0 / 614 |
| Q05 | [0,0] | 0 得 UNSAT | GUIDED_EXHAUSTED | 1 | 915 / 1967 |
| Q06 | [0,0] | 0 得 [3] | GUIDED_EXHAUSTED | 2 | 1283 / 2001 |
| B01 | [1,0] | 无轮次，UNSAT | STATIC_UNSAT | 0 | 0 / 664 |
| B02 | [1,1] | 1 得 [5] | GUIDED_EXHAUSTED | 3 | 1471 / 2217 |
| A06 | [1,3] | 1、2 得 [1,2] → [4,3] | GUIDED_PREFIX_BOUND | 6 | 1787 / 2527 |
| C15 | [1,2] | 1、2 得 [1,1,3] → [3,1,4] | GUIDED_EXHAUSTED | 11 | 1899 / 2905 |
| K01 | [1,2] | 1 得 [4] | GUIDED_SIZE_BOUND | 3 | 1434 / 2626 |
| K02 | [1,2] | 1 得 [1,4] | GUIDED_PREFIX_BOUND | 5 | 1761 / 2653 |
| K03 | [1,3] | 1、2、3 得 [1,2] → [2,3] → [3,4] | GUIDED_EXHAUSTED | 11 | 1832 / 2752 |
| K12 | [1,3] | 1 得 [2,4] | GUIDED_PREFIX_BOUND | 5 | 1354 / 2099 |
| K14 | [1,3] | 1、2 都得 [3,5] | GUIDED_PREFIX_BOUND | 5 | 1420 / 2249 |

C15 在 b=2 的第一份模型给出改善见证 [2,1,4]，随后完整重证得到 [3,1,4]。K14 在 b=2 仅有一次 DELTA，UNSAT 后沿用 b=1 的原图和绑定。K02 的 F 下界为 1，残余规模下界为 5。K12 的 F 上界为 2，规模在等号处安全早停。

## 旧数据与此次运行的计量

| C15 记录 | 按 b 排列的调用数 | 各轮毫秒 | 合计次数 | 轮次累计毫秒 | 总毫秒 |
|---|---|---|---:|---:|---:|
| 原归档 adaptive，回算 | 1, 5, 7, 7 | 797, 505, 291, 208 | 20 | 1801 | 2547 |
| 新调用 adaptive | 1, 5, 7, 7 | 945, 648, 364, 288 | 20 | 2245 | 3211 |
| 新调用 full | 7 | 1758 | 7 | 1758 | 2654 |
| 新调用 guided、both | 5, 6 | 1524, 375 | 11 | 1899 | 2905 |

历史 36 例第二层开启时 adaptive 旧顶层合计 102，逐轮合计 234，full 均为 104。此次原版外部请求的 adaptive 共 95 轮、234 次决策，full 共 36 轮、104 次决策。新顶层等于逐轮合计。不同时间来自真实独立进程，不能把旧日志当作新性能基线。

| 外部矩阵 | 真实请求 | OPTIMAL | UNSAT | INVALID_INPUT | UNSUPPORTED | 独立复验 |
|---|---:|---:|---:|---:|---:|---:|
| 上轮原始 | 241 | 195 | 34 | 10 | 2 | 241/241 |
| 第二轮 | 327 | 234 | 81 | 8 | 4 | 327/327 |

第二轮有 213 次 Macro、30 次 ATLAS-B、30 次 Tiny 和 54 次 SMT 请求。重放 780 个 Macro 模型、67 个 ATLAS-B 模型和 1342 个 SMT 模型，零差异。Tiny 的 30 次枚举每轮保留图数和绑定数。上述请求、模型和输入是不同计量单位。独立外部枚举为 66 个合法输入、187 个前缀、1784 个可行图与绑定组合，可能含拓扑编号重复。

JVM 和 Python 原有测试全部保留。原种子 21267 的 36 个随机问题给出 20 OPTIMAL、16 UNSAT，144 次四路差分零差异。另有 11 个组合模板、12 项边界、24 次输入拒绝检查。新增种子 715393、130783、991819 各 20 例，B 覆盖 1–5。原构造和单点变化的独立枚举得到 36 个可行问题、24 个无解问题、180 个前缀和 78 个可行图与绑定组合。实际执行 69 个 guided 轮次。所有可行图都满足静态和残余界，每轮和最终结果均与枚举及 Tiny 完整域吻合。

## 故障注入

- JVM 分派前 UNKNOWN 计 0 次，原始 SAT 后解码失败计 1 次并保留 backendStatus。第二轮、锁定前及 DELTA 期间的 UNKNOWN 分别保留 4、3、5 次。无最终证书、目标或有效见证。
- Z3 分派前、解码前、锁定前及弹栈前的注入分别计 0、5、10、1 次。四者 push/pop 分别为 2/2、10/10、16/16、2/2。旧测试还强制第二次 check 返回 unknown，检查中断不会被当成 UNSAT。
- 适配器故障测试用受控子进程写出一次已返回事件、一次启动和半条写入，强杀后恢复 knownSolverCalls=1、总数 null。另有 Macro 与 SMT 各一次真实 1 毫秒超时，均为 TIMEOUT，metricsComplete=false。这些负向测试按预期失败，不计入正常求解均值。

## 小规模机制研究

九例 A06、B09、B10、C10、C11、C15、K03、K11、K14 使用相同 B、目标、二层商、JDK、后端与 120 秒总期限。所有配置逐轮同判定且目标一致。具体每例与原始进程输出见 study/pairs.json 及对应 r2 目录。

| 复用 | 轮次 | 构建 / 命中 | DELTA SAT / UNSAT | 调用 | 模型字节 | 端到端合计毫秒 |
|---|---:|---:|---:|---:|---:|---:|
| off | 23 | 23 / 0 | 0 / 0 | 100 | 647995 | 23809 |
| catalog | 23 | 9 / 14 | 0 / 0 | 100 | 647995 | 24784 |
| delta | 23 | 23 / 0 | 6 / 5 | 70 | 477168 | 23061 |
| both | 23 | 9 / 14 | 6 / 5 | 70 | 477168 | 23432 |

八例停止规则配对从 classic 的 19 轮、50 次决策、301025 字节、19973 毫秒变为 enhanced 的 11 轮、42 次、250175 字节、19277 毫秒。11 例 SMT 配对各为 43 轮。fresh 使用 189 个实例、639 次 check、4574373 字节、10546 毫秒。incremental 使用 48 个实例、635 次 check、4719606 字节、9407 毫秒，跨轮命中 141 次，824 次压栈与弹栈配平。不同 SAT 见证可能改变二分轨迹，C15 两种会话分别检查 90 和 86 次。

每个配置独立预热一次，三次轮换次序重复。表中为端到端毫秒中位数及绝对中位差，全部测量、预热和极值见 study/summary.json 与 study/K03.json、study/K14.json。

| 样本 | off | catalog | delta | both |
|---|---:|---:|---:|---:|
| K03 持续改善 | 2350 ± 50 | 2346 ± 5 | 2249 ± 54 | 2199 ± 1 |
| K14 无改善 | 2348 ± 4 | 2347 ± 2 | 2199 ± 4 | 2147 ± 50 |

单开目录复用的配对总耗时反而更高。C15 的 both 用 2905 毫秒，off 用 2706 毫秒。K01 的增量 SMT 为 696 毫秒，fresh 为 649 毫秒。小目录构造、进程启动、假设栈和额外探测的相对开销会影响读数。两批外部运行部分并行，单次耗时受并发影响。不能据此声称普遍加速或把 Z3 的持久化解释为底层 Macro SAT 加速。

## 复现与交付

联合环境为 WSL2 Ubuntu 26.04、OpenJDK 21.0.13.1、Maven 3.9.9、Python 3.14.4、Z3 4.14.1，TeX Live 2026。以下是实际联合入口，完整环境和两批原始命令见 [REPRODUCING.md](REPRODUCING.md) 及归档 commands 目录。

```bash
export PDFLATEX=pdflatex.exe LATEXMK=latexmk.exe
export LIBZ3="$(python3 -c 'import pathlib,z3; print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
python3 -B scripts/validate_round2.py --kit "$R2" --v1 "$V1" --output "$OUT"
```

联合源码清单的 SHA-256 为 `669b91da52160dde1f97eba7d9d37368be3951219a0e38ba084f64bdae11f9b2`。冻结范围含原版 ATLAS、2276 个数据文件、102 个历史 ABC 工件及旧稿。本地原先不存在 results 目录，未建立或覆盖历史实验结果。旧稿选择及工作区两份 TeX 的比对在 baseline/paper.txt。全稿生成器只从旧合稿和新 TeX 生成 paper-round2。独立证明原版在 theory/round1。合稿引用均解析，继承的 BibTeX 有 15 条不完整出版信息提示，未填入未经核实的字段。

对基线 git archive 的干净副本执行 git apply --check、应用及逐文件比对，再运行构建、C15、A06 和固定图检查。Windows 外部目录使用 `git -c core.autocrlf=false apply` 保持 LF。保留原始 acmart.cls 文件头的五处行尾空格，脱离仓库应用时 Git 可能提示这五行。最终交付的 MANIFEST.json 和 SHA256SUMS 给出文件数、字节数和单独归档校验值，避免把归档自身哈希写回归档内。
