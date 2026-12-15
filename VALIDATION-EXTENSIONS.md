# MacroATLAS-new 三项扩展联合验收

2026-12-16 在本地 main 工作树完成。基准 HEAD 为 `31dbf65ebd05297874daab4df5cd779067d04fd8`。受检实现已提交为 [d394f96](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/d394f9670f5c1b9954943740b321d53e688d2010)。本文依据最终同版运行 [joint-01](artifacts/abc/joint-01/)，前期联调目录只用于问题追溯。也可读取 [机器摘要](acceptance-summary.json)、[用法和语法](docs/extensions.md)、[进展及故障修复](docs/extension-progress.md) 与 [strong Until 单独记录](docs/strong-until-progress.md)。

[下载 70 个变更文件](artifacts/abc/MacroATLAS-ABC-changes.zip) · [下载完整验收证据](artifacts/abc/MacroATLAS-ABC-evidence.zip) · [校验归档及重放步骤](artifacts/abc/README.md)

## 证据边界

- 初始仓库无本地差异。构建时已有 65 条修改或新增文件记录，见 [构建状态](artifacts/abc/joint-01/status.log)。构建后只补充使用说明、进展和验收文档。机器摘要的 changeList 列出实现快照中的 70 个文件。后续发布增加了归档、稿件副本和仓库内链接。
- [构建前](artifacts/abc/joint-01/source-before.json)及[完成后](artifacts/abc/joint-01/source-after.json)的 173 个文件逐项相同。清单覆盖 method、baselines、lib、pom.xml、scripts、examples 和 theory。以按路径排序的文件名至 SHA-256 映射的紧凑 JSON 字节求摘要，得到 `a7f24b387cc3915534dfaeac47f4971fc23150667137d0f91f49bd4f6a2993ce`。此值是本地内容指纹。
- 原始扩展包 ZIP SHA-256 为 `61e95b8a8e90c4f4c4f8406caaab1c14beaf0aeb2144022b7da64dbc5a8454a5`。[运行前](artifacts/abc/joint-01/kit-before.log)和[运行后](artifacts/abc/joint-01/kit-after.log)均有 90/90 项匹配。expected.json、参考实现、验收程序和输入未编辑。验收使用外部包原始文件，与 examples/extensions 中的手工开发例分开。
- [实际环境](artifacts/abc/joint-01/versions.log)为 WSL2 x86-64、Ubuntu 26.04 LTS、OpenJDK 21.0.13.1、Maven 3.9.9、Kotlin 1.7.0、Python 3.14.4、Z3 4.14.1、AlloyMax 1.0.3 和 TeX Live 2026。扩展决策使用 SAT4J，旧的加权求解仍使用仓库 Open-WBO。两个求解库的文件散列已记录。单请求总时限 120000 毫秒，未放宽。
- [冻结目录差异检查](artifacts/abc/joint-01/frozen-after.json)及[新文件检查](artifacts/abc/joint-01/untracked-after.json)都退出 0 且日志为空，范围含 datasets、baselines/atlas、results。原仓库历史结果未复制。旧的 623 对 trace 全量检查仅做哈希、输入和编译兼容性验证。旧单元测试保留各自的既有小型求解检查。未执行大规模性能或编码规模实验。

## G1–G7 矩阵

每行列独立核对口径。G1–G3 与 G5 复用 G6 的外部调用，G4 与 G5 复用部分单元测试。门槛之间不能加总。超时和未知列只统计意外结果。故障注入用例要求真的产生非成功状态。每行的命令、退出码、版本引用、相对日志路径和代码路径见机器摘要同名 gate。所有列出的验收命令退出 0。

| 门槛 | 结果 | 通过 / 总数 | 失败 | 跳过 | 未知 | 超时 | 差异 | 缺失 | 计数及主要证据 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| G1 | PASS | 43 / 43 | 0 | 0 | 0 | 0 | 0 | 0 | A 组 42 次及额外 [A04 缺省参数](artifacts/abc/joint-01/omitted/result.json)，另核对 C15 |
| G2 | PASS | 93 / 93 | 0 | 0 | 0 | 0 | 0 | 0 | B01–B15 的 93 次调用，[组合与键测试](artifacts/abc/joint-01/project/jvm.log) |
| G3 | PASS | 94 / 94 | 0 | 0 | 0 | 0 | 0 | 0 | C01–C15 的 94 次调用，[逐层查询示例](artifacts/abc/joint-01/blackbox/C15-macro-adaptive-B-on/round-2/queries.jsonl) |
| G4 | PASS | 207 / 207 | 0 | 0 | 0 | 0 | 0 | 0 | [JVM 129](artifacts/abc/joint-01/build.log)、[Python 19](artifacts/abc/joint-01/python.log)、[U 12](artifacts/abc/joint-01/until.log)、[种子 36 和模板 11](artifacts/abc/joint-01/project/summary.json) |
| G5 | PASS | 62 / 62 | 0 | 0 | 0 | 0 | 0 | 0 | D 组 12、补充拒绝 24、预算及入口 12、[JVM 8](artifacts/abc/joint-01/project/jvm.log) 与 [Python 6](artifacts/abc/joint-01/project/python.log) 契约测试 |
| G6 | PASS | 241 / 241 | 0 | 0 | 0 | 0 | 0 | 0 | [run](artifacts/abc/joint-01/run.log) 与 [verify](artifacts/abc/joint-01/verify.log) 逐一检查同批结果 |
| G7 | PASS | 7 / 7 | 0 | 0 | 0 | 0 | 0 | 0 | 构建、帮助、独立证明、合稿预览、示例文档、冻结检查和前后指纹七类交付检查 |

### 独立性和实际求解

- JVM 原有 121 项、新增 8 项。Python 原有 13 项、新增 6 项。保留 U 与 U-free 测试。独立 BFS 验证每种配置的 1365 个长度至 5 的词，遍历可达状态、最短词及追加算子。8 种算子、5 种比较、4 个边界值产生 160 组基本检查，另含超长十进制整数。
- 项目种子 21267 对 36 个小问题逐个调用四个真实求解器共 144 次，20 个最优、16 个无解。另有 11 个模板组合任务共 44 次。包括重复目标、空目标集、嵌套且共享的 Until、不同父节点与端口、两条私有链、可选激活、五级优先级、有限尾停留与前缀。覆盖 B=2–5 和 1–2 个 AP。手工篡改边、身份、计数、得分和命中项会被拒绝。
- 外部 36 个语义请求分别执行宏 adaptive 的开关对照、宏 full、ATLAS-B full、Tiny full、SMT full，共 216 次。另有 13 个 fixed 和 12 个预期拒绝。合计 195 个 OPTIMAL、34 个 UNSAT、10 个 INVALID_INPUT、2 个 UNSUPPORTED。原版 ATLAS 回退次数为零。宏共 127 次、ATLAS-B 和 Tiny 各 36 次、SMT 42 次。[独立参考枚举](artifacts/abc/joint-01/reference.log) 的 36 个任务与 113 个局部域单独记账，输出与随包参考日志逐字节相同。
- [二次证据核查](artifacts/abc/joint-01/proofs.log)覆盖上述外部 229 次语义求解、项目 188 次及单独省略参数的 A04，共 418 次、643 轮。读取 1284 个 Alloy 模型、1070 个 SMT 模型及 Tiny 穷举记录。重算 546 个中途可行见证与 387 个最优轮见证，另有 256 轮无解。627 级有严格更优排除记录、74 级达到数值极界、128 级由枚举覆盖。58 个宏轮次发生真实的第二层目录缩减。检查脚本核验保存的查询、锁定和求解器判定，未声称提供独立可检查的 SAT 证明对象。
- 三条 JVM 路径共享类型化前端和展开解释器。宏直接编码 anchor、port、fiber 与单位，ATLAS-B 使用真实节点及 l、r，Tiny 流式枚举所有合法身份映射。Python 另读原文，并以有穷右见证析取编码强 Until。测试用替身只出现在故障注入测试内。两个 1 ms 真实超时、第二轮中断、较高层 UNKNOWN、局部最优后超时及解码失败均按非决定状态处理，不产生全域证书。

## 原始验收输入的真实结果

下表取强制宏、adaptive、第二层开启。列出每轮的完整目标，符号 ∅ 表示该轮已证明 UNSAT。k 是最后测试的二元上限，used 是见证的实际二元数。

| 请求 | B | k / used | 从 k=0 开始的向量 | 最终证书 |
|---|---:|---:|---|---|
| A01 | 1 | 0 / 0 | [1] | EXHAUSTED |
| A02 | 5 | 0 / 0 | [2] | SIZE_BOUND |
| [A03](artifacts/abc/joint-01/blackbox/A03-macro-adaptive-B-on/result.json) | 5 | 1 / 1 | ∅ → [3] | SIZE_BOUND |
| A04 | 4 | 3 / 3 | ∅ → ∅ → ∅ → [4] | EXHAUSTED |
| A05 | 4 | 3 / — | ∅ → ∅ → ∅ → ∅ | EXHAUSTED |
| [A06](artifacts/abc/joint-01/blackbox/A06-macro-adaptive-B-on/result.json) | 4 | 2 / 2 | ∅ → [1,2] → [4,3] | PREFIX_BOUND |
| [B02](artifacts/abc/joint-01/blackbox/B02-macro-adaptive-B-on/result.json) | 5 | 3 / 1 | ∅ → [5] → [5] → [5] | SIZE_BOUND |
| [C02](artifacts/abc/joint-01/blackbox/C02-macro-adaptive-B-on/result.json) | 3 | 2 / 1 | ∅ → [0,3] → [0,3] | EXHAUSTED |
| [C10](artifacts/abc/joint-01/blackbox/C10-macro-adaptive-B-on/result.json) | 4 | 3 / 1 | ∅ → [2,1,4] → [2,1,4] → [2,1,4] | EXHAUSTED |
| [C11](artifacts/abc/joint-01/blackbox/C11-macro-adaptive-B-on/result.json) | 4 | 3 / 1 | ∅ → [2,0,2] → [2,0,2] → [2,0,2] | EXHAUSTED |
| [C15](artifacts/abc/joint-01/blackbox/C15-macro-adaptive-B-on/result.json) | 4 | 3 / 2 | ∅ → [1,1,3] → [3,1,4] → [3,1,4] | EXHAUSTED |

A03 的 U(x0,x1) 满足规模等号 3=1+2。A06 的两节点解只保留一个端口，继续后四个端口全部保留。B02 返回 U(x0,F(F(x1)))，强制 x0 直连与两个 F 同时成立。C02 交换 Until 端口得零分。C10 先最大化 F，C11 先最大化有序端口，得分按各自的优先级顺序报告。

C15 实际展开 DAG 如下。0 由三个端口共享，两个 And 节点分别具名。1 的两个端口都保留，3 的左端口保留，右端口插入 F 后失去直接得分。第二轮有边界更小的解，但只有一个命中。k=2 时依次排除至少四个命中、锁定三命中后的零个 F、锁定 [3,1] 后规模至多 3。三个命中低于粗上界四，因而运行至 k=3。

```json
{"dag":[{"op":"x0","args":[]},{"op":"And","args":[0,0]},
        {"op":"F","args":[0]},{"op":"And","args":[1,2]}],
 "bindings":{"And0":3,"And1":1},"objective":[3,1,4]}
```

## 对应实现与理论

令 K 为 method/src/main/kotlin/cmu/s3d/ltl。完整文件清单见 acceptance-summary.json 的 changeList。

| 位置 | 变更 |
|---|---|
| K/app、K/experiment、K/samples2ltl | 正式入口、实验入口、预算与轨迹段处理 |
| K/extensions/Problem.kt、ProblemCompiler.kt | 无 b 的类型化语言、名称闭包、目标及计数观察 |
| K/extensions/Search.kt、AlloyDecisions.kt、LegacyBridge.kt、ExtensionMain.kt | 精确逐层锁定、证书、统一状态和旧入口桥接 |
| K/macro/fiber、kernel、search | 全局 BFS、形状键、观察回放、槽位、标签、解码和具体核验 |
| baselines/atlas_b、K/extensions/OrderedEnumeration.kt 和 Expanded.kt | 显式求解、完整有序 DAG 枚举、展开图解释器 |
| baselines/oracle | 独立解析、固定规模 Z3 编码、按全规模排除、见证解释与测试 |
| method/src/test、scripts、examples/extensions、pom.xml | JUnit 契约、Tiny 接口、构建、运行、示例及可重放差分 |
| theory、docs、README.md、REPRODUCING.md | 独立证明、正文插入段、非覆盖预览、旧 U 归档、使用和复现 |

[7 页补充](theory/extensions.pdf)和[源文件](theory/extensions.tex)给出完整假设、七个引理或定理、双向证明、伪代码和复杂度。[正文插入段](theory/manuscript-extension.tex)与[23 页预览](paper-extensions-draft/main.pdf)分别交付，保留 paper/main.tex 和 main.pdf 原稿，[编译日志](artifacts/abc/joint-01/manuscript.log)和[文件摘要](artifacts/abc/joint-01/paper-hashes.log)可核对。

适用范围为 v1 及说明中保留的完整旧模板。任意 Alloy、观察任意私有节点的新跨链关系、枚举全部并列最优图均超出保证。第二层只对当前规范化样本形状成立。接口返回的全域保证只涉及给定 B、字母表和约束。大规模实例可能耗尽资源，未得决定时不能推断 SAT、最优或 UNSAT。原始套件只是输入字母表的选择，ATLAS-B 仍是受同域约束的显式基线。

## 实际命令与重放

以下为验收时的 WSL2 命令。新检出的工作树可按[归档说明](artifacts/abc/README.md)解压 KIT，使用[复现说明](REPRODUCING.md)中的新 RUN 目录执行。

```sh
KIT="$(realpath ../extension-evidence/kit)"
RUN="$(realpath ../extension-evidence)/joint-01"
PDFLATEX=pdflatex.exe python3 -B scripts/validate_extensions.py --kit "$KIT" --output "$RUN"
python3 -B ../extension-evidence/inspect_proofs.py "$RUN"
```

总命令内部执行 sh scripts/build.sh、Python unittest discover、scripts/check_until.py、scripts/check_extensions.py --seed 21267 以及外部 reference.py、accept.py plan、run 和同目录 verify。逐条可复制命令见 [REPRODUCING.md](REPRODUCING.md)。[帮助](artifacts/abc/joint-01/help.log)列出开关。每条命令的实际工作目录和退出码可在 joint-01 下相应 JSON 中核对。单次求解的实际参数、展开图、模型和锁定证据在各自输出目录内。
