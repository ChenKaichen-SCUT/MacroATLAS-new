# A、B、C 联合实施记录

本轮基于 MacroATLAS-new 的 31dbf65ebd05297874daab4df5cd779067d04fd8。启动时 git status --short 无输出，远程 main 一致。仅本地开发。遵照用户的延期合稿要求，证明独立编译，论文正文和历史结果保持原状。上次 U 工作见 [单独归档](strong-until-progress.md)。

## 2026-12-16 基线与执行队列

- 已通读下载的 MacroATLAS-implementation-guide.md 第 0–7 节。起初附件只有指引，Windows 三盘及 WSL 工作区未找到配套 ZIP、C15.trace 或验收器。已请求补充原包。严禁用自建用例替代 G6。
- 基线命令为 git status --short、git rev-parse HEAD、git ls-remote origin HEAD refs/heads/main、sh scripts/build.sh。基线日志位于工作树同级 extension-evidence/base/。
- A03、A06、B02、C02、C15 先检测统一入口。然后实施无预算问题定义、两级键、真实宏和显式后端、Tiny、独立 SMT、逐级精确优化、完整调度，完成 A/B/C 共同核验。
- 之后执行指引 6.2、6.3 全部命令、编译理论、核对冻结文件，按 G1–G7 逐项汇总。当前 G1–G7 均待执行。出现失败在下方追加命令、原因及重跑记录。

## 2026-12-16 第一轮联调

- 基线构建 121/121。自建示例 A03、A06、B02、C02、C15 调用缺失的 scripts/solve_extensions.py，均退出 2。输出在 ../extension-evidence/base/*.log。这些仅为开发输入。
- 实施预算无关 IR、计数观察、两层 fiber 键、再提取、宏与显式决策、Tiny 流式枚举、Python 独立解析、见证复算及 Z3 全规模探测。保留旧的固定预算分析重载以通过明确测试空 b 的历史契约。正式入口走无 b 的 compile。
- Maven 离线缓存的镜像 ID 不符，按项目 settings 在线构建成功。MatchedDecisions 内 StringBuilder.indices 遮蔽成员，改为 nameIndices。Alloy 的 Int 函数返回单元素关系，run1 和 run2 按数字读取时出现 VERIFICATION_FAILED。改为读取唯一元组后，run3 的八个 JVM 三路用例和 run4 的八个 SMT 用例一致。C15 的四轮为无解、[1,1,3]、[3,1,4]、[3,1,4]。
- 从指引所在原始回复取得完整 MacroATLAS-extension-kit.zip，SHA-256 为 61e95b8a8e90c4f4c4f8406caaab1c14beaf0aeb2144022b7da64dbc5a8454a5。解压至 ../extension-evidence/kit，指引与原附件散列相同。已读 START、两个脚本、所有 42 对输入、预期和参考日志。sha256sum -c、reference.py 与 plan 正常。
- trial1 执行原包 accept.py run 时，宏结果的 sampleQuotient 被内部布尔类型覆盖，触发 wrong mode。保留失败输出，改成协议字符串，待同版本整批重跑。CLI 接入时 coverage 异常分支引用局部变量 b，改用原始参数。后续验证详见文末。

## 2026-12-16 端到端核对

- 试运行 trial1 的 241 次调用有 121 条模式字段错误。完成字符串修正后，trial2 在独立构建目录执行原始 accept.py run、verify，均为 241/241。未改预期文件。
- build2、build3 各通过 129 项 JVM 测试，含原有 121 项、新增 8 项。oldPython.log 的原有 13 项、newPython.log 的新增 6 项和 oldUntil.log 的 12 个四路算例均通过。两个旧 JVM 入口省略预算和策略时均通过 A04 的 b=3。新增两私有 Neg 端口、整数边界、篡改和故障注入验证。
- 对编译计划禁用只有旧目标的模型构造，独立保留逐级排除记录。给计数单位添加跨算子的互斥标记，检查所有输入位和旧输出元数据。旧的命名弱化、Robot 和命题模板继续作为组合编译的一部分。
- trial3 执行 python3 -B scripts/check_extensions.py --seed 21267 --output ../extension-evidence/trial3，36 个生成任务有 20 项最优、16 项无解，144 次真实求解无差异，另有 12 次入口与预算边界、24 次拒绝检查。追加 legacy 模板和计数组合的合成任务至 trial4 检查。下一步完成理论、复现、冻结摘要和最终同版联合运行。

## 2026-12-16 组合约束与理论复核

- trial4 中新写的 Robot 合成测试最初以为两个旧 AP 都必须出现。四路都给出 And(x0,F(x0))，该图有两个不同直接孩子，保留两对旧边，规模为 3。只有主动要求两个 AP 都可达才需要 4。保留原始输入并按此推导检查软 AP，另增强制两个 AP 的独立对照，两个断言分别检查 [2,3] 和 [2,4]。旧测试及验收包的参考答案未改动。trial5 的 11 个合成任务均四路一致。
- 为 Python 独立编码补充每个旧项的真实命中布尔值和展开计数，对任何后端的报告都可复算。测试还主动篡改命中值。为 Tiny 的穷举证书补充前级、方向和范围。
- 编译独立理论说明，逐页查看 7 页渲染。另用 theory/prepare_draft.py 把强 Until 版本复制到新的 paper-extensions-draft 目录，在副本中替换算法、加入组合约束引理、字典序定理和基线说明，编译为 23 页。保留原稿和历史数字。
- 冻结实现与测试后执行 PDFLATEX=pdflatex.exe python3 -B scripts/validate_extensions.py --kit ../extension-evidence/kit --output ../extension-evidence/joint-01。构建前源文件清单及 SHA-256、版本、Git 状态和完整命令均在该目录。最终同版结果见下方验收记录。

## 2026-12-16 最终同版联合验收

- joint-01 进程退出 0。构建前后 173 个实现、测试、脚本、依赖、示例与理论文件的指纹均为 a7f24b387cc3915534dfaeac47f4971fc23150667137d0f91f49bd4f6a2993ce。源码和测试在本次验收期间未改动。后补验收记录与使用说明不计入该指纹。
- JVM 129/129，Python 19/19，旧 U 四路 12/12。项目差分 36/36，合成模板组合 11/11，额外拒绝 24/24，入口与边界 12/12。两个真正的 1 ms 超时正确以失败状态退出。没有意外超时或未知。
- 外部参考枚举核对 36 个任务下的 113 个局部域，原始 run 与同目录 verify 均为 241/241。195 个最优、34 个无解、10 个非法和 2 个超出语法。无回退，无缺失，无差异。前后 90 项包指纹一致。单独省略 b 和策略运行原包 A04 也得到第 3 轮 [4]。
- python3 -B ../extension-evidence/inspect_proofs.py ../extension-evidence/joint-01 核对了 418 次语义调用的 643 轮，627 级严格更优排除、74 级极界、128 级穷举覆盖。python3 -B ../extension-evidence/collect_summary.py ../extension-evidence/joint-01 汇总命令、版本和实际计数。G1–G7 全部 PASS。以 [联合报告](../VALIDATION-EXTENSIONS.md)和[机器摘要](../acceptance-summary.json)为准。
- 验收阶段仅在本地修改和验证，未运行全量性能实验。原稿未覆盖，合稿预览独立保存。

## 仓库交付

- 验收后将 70 个变更文件提交为 [d394f96](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/d394f9670f5c1b9954943740b321d53e688d2010)。逐一核对 173 个源码和依赖文件，内容与验收指纹一致。
- [公开归档](../artifacts/abc/README.md)含代码变更包和完整证据包。证据中的本机用户名已隐去。重新解压后，90 个验收包文件校验通过，241 次调用的独立复验全部通过，643 轮证据的复核输出与原始记录一致。
- [论文合稿预览](../paper-extensions-draft/main.pdf)和可编辑源码随仓库单独提供。
