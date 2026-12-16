### 10.1 全部签收才算完成

| 门槛 | 通过条件 | 应保留的证据 |
|---|---|---|
| R0 基线与冻结 | 同一实现完成最终运行，旧数据、论文和两个外部包未被改动 | HEAD、版本、前后快照、受保护树与未跟踪文件清单 |
| R1 解析 | Q01–Q16 正确，X01–X06 按约定拒绝，既有模板通过 | 源文位置、结构化条件、两套独立解释、拒绝诊断 |
| R2 统计 | 正常、失败、强杀、静态排除均可对账，旧 C15 和36例历史日志重算正确 | 逐调用日志、计时表、汇总程序、故障注入输出 |
| R3 区间与早停 | 静态及动态证书与独立预期一致，篡改会被拒绝 | 计划来源、边界证明、局部和完整域对照 |
| R4 原生语义 | 58 个固定图的原生判定、Kotlin 和 Python 三者一致，二元与共享新增检查通过 | 原生 ALS、固定图、分类与结构真值、逐图差异表 |
| R5 复用 | 实际目录构建与复用、DELTA 改善和无改善分支、Z3 跨轮实例、栈平衡及隔离都通过 | 计数、会话标识、严格改进证据链、负例、机制研究报告 |
| R6 全回归与差分 | 上轮原始 241 次真实外部调用通过，新矩阵 327 次真实调用通过，两批分别独立复验，新增随机差分和失败路径全部符合预期 | JVM/Python 构建测试、原有 Until 与组合测试、两次 run 和 verify 完整记录、新查询重放及全量模型 |
| R7 理论与论文 | 独立理论和英文完整合稿可编译、证据边界与实现一致 | TeX、PDF、编译日志与方法页目检、proof-map、旧稿保护记录 |

## R0 基线

HEAD 8623b6e08e282ad3b1015869ca448da58dd4abcd，起始 git status --short -uall 为空。证据根目录为仓库外的 round2-evidence。baseline/run-baseline.sh 记录解包校验、自测、参考重算、原生固定图、会话探针、构建及三个旧版求解，逐项退出码见 baseline/exit.log。旧版 Q01、Q02 均返回 UNSAT，第一项错误。C15 旧版真实自适应结果为 [3,1,4]。baseline/freeze.py 记录两个外部包、历史工件、原稿和数据的逐文件 SHA-256。保留上一轮独立理论和生成器于 theory/round1。

## P0 与 P1/P2 首轮联调

新增 RoundTwoTest 的空域反例。Kotlin ProblemCompiler 与 Python extension_spec 分别先保留括号、绑定、块、跨度和显式合取，再降级量词。guard 后件由真实 Neg 数量控制，两个商保留首算子与饱和计数，Expanded 和 Python 可单独核验结构。第一次 sh scripts/build.sh 发现拆分 samples 后残留右括号，已去掉，dev/p0-build2.log 为 130 项通过。python3 -B -m unittest discover -s baselines/oracle 通过 19 项。

引入 BinaryBoundAnalyzer、Search 的逐次事件和跨轮累计、MacroSession 与 PreparedMacroData、原生严格改善探测和按 n 分层的独立 Z3 Session。dev/smoke1/all.log 记录 §9.2 命令和扩展小试。Q01 得 [1]，Q02 和 B01 静态排除，B02 得 [5]，C15 两轮 11 次决策，K14 的第二轮仅一次排除，A06 增量 Z3 的 45 次 push 与 pop 平衡。这里只记录开发运行，最终按联合快照重新验证。

## 验证工具、理论与合稿

原生逐图对照 scripts/round2_native.py 的开发运行在 dev/native1，58+27 个图零差异。scripts/round2_audit.py 对比原始输入与模型日记。检查协议时发现 Jackson 默认把 kMin/kMax 写成全小写，给两个 getter 加显式名称，dev/smoke2 已重跑。dev/pilot 由原检查器抽取 72 个 guided 配置执行，全部符合。dev/rand1 的 3×20 组得到 36 OPTIMAL、24 UNSAT。dev/entry1 覆盖三入口各两个任务和六个冲突选项，dev/faults 和 dev/smt-tests.log 记录故障测试。

按 7 项命题重新写独立证明，旧版已完整保留。sh scripts/build_theory.sh 生成 8 页。python3 -B theory/prepare_draft.py 从旧稿生成英文合稿，单一方法源与正文同步。latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex 得 17 页。初稿的 ACM 卷期占位信息已改用非出版草稿选项去掉。开发构建日志 dev/theory1.log 和 dev/paper2.log。最终联合验证入口为 scripts/validate_round2.py。

## 最终快照与签收

联合入口 python3 -B scripts/validate_round2.py --kit "$R2" --v1 "$V1" --output "$OUT" 运行在 round2-evidence/joint-01。32 条命令均退出 0，前后 199 项源码哈希、依赖、外部包和保护目录一致。133 项 JVM、23 项 Python、12 例 Until、36 个旧随机任务和 60 个新随机任务通过。原始 241 次及第二轮 327 次运行、独立复验全部通过。重放 2189 个模型零差异。逐图三方对照、5 项篡改、错误状态与目录隔离检查均符合预期。详见 VALIDATION-ROUND2.md 和 acceptance-round2.json。

PDF 逐页检查记录在 pdf-review.md。合稿保留旧书目元数据的 15 条 BibTeX 提示。小试记录单独保留负结果，目录复用不保证缩短总耗时。K03 与 K14 各配置预热后重复三次，原始数据见 study/。

干净目录首次试应用发现系统 Git 将 LF 自动转换为 CRLF，已用 core.autocrlf=false 应用并逐文件比对。干净副本重跑构建、C15、A06 和 85 个固定图。最终补丁包含独立验证之后完成的报告和日志索引，执行源码与验证快照相同。没有改动历史数据或旧稿，没有发布到远程。

## 验收后的 GitHub 交付

用户随后要求推送到 MacroATLAS-new。实现提交 [f92066c](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/f92066c167945cbee7062be0d191cccfe50d9a78) 中的 62 个变更文件均与本地交付清单逐字节一致。另行归档[源码、补丁和公开验证证据](../artifacts/round2/README.md)。运行 `bash artifacts/round2/verify-archives.sh` 从公开版重新解包，两批复验分别通过 241/241 和 327/327，2,189 个模型重放无差异。详见[复验输出](../artifacts/round2/archive-check.txt)。
