# 第三轮验收报告

**未通过项目为零。** 适用范围是下文界定的约束片段和有界正确性。正式性能实验 0，真实 benchmark 求解 0，无约束数据集求解 0。未执行的历史测试逐项见 [测试迁移表](docs/test-migration.md)。

[算法提交](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/40229f5dca64a65f87b1a854df8d902d6b4d54f2) · [交付包](artifacts/round3/README.md) · [机器记录](acceptance-round3.json) · [完整命令](REPRODUCING.md) · [调试过程](docs/round3-progress.md) · [约束矩阵](docs/constraint-coverage.md) · [理论映射](proof-map.md)

起点 a7836fffa4faf03c9a60f772e8f21927ed624927。联合运行的源码摘要为 `1a09241c0e990acb52530945dd2312c21dc8056f4e01c85917bfabbbc80e2e3a`。下表路径相对证据包的 `round3-evidence/joint-02`。本次从同一源码快照重新运行全部矩阵。旧结果只用于历史计量核对和错误证书反例。

## 七项工作

| 项目 | 实现结果与证据 |
|---|---|
| P0-1 修复作用域 | 全部受支持量词按最大右侧显式合取读取，块相邻式和括号外合取分开。P1、P4、P6、P9、P10、T19、T20 均恢复规模 1 的解。见 new/P、new/TZ |
| P0-2 旧模板审计 | 19 个 Rule 均有原文、绑定树、观察、编码、剪枝、正反图。两类 Robot 是可选身份适配。Weakening 只接受有完整依赖块与外形的指定语法。见 [JSON](docs/constraint-coverage.json) 和 templates |
| P0-3 源语义 | 补充第 1–4 页给出源对象、类型、词法绑定、闭合后件、模板与向量等价。A–C 为引理 1–3，D 为定理 4 |
| P1-1 条件编译 | 所有图对象、非 AP、AP 与八个启用算子标签域。Kotlin 与 Python 分别解析和检查。Macro 两层代表、ATLAS-B、Tiny、SMT 以及旧入口均接入。见 entry3、new、project |
| P1-2 原生对照 | 原始硬事实直接固定图求真，另核对样本与向量。四引擎返回的有序图回查独立表，检查所有 338 个搜索轮次和 238 个有解最终记录。见 independent-records.json |
| P1-3 全局证明 | 补充第 5–12 页引理 5–8、定理 9–13 连接两层观察、收缩展开、强 Until、阈值、覆盖、早停、复用和有界最优性。正文第 3–5 节给出主要证明 |
| P2 同版与交付 | 限定 JVM/Python 测试白名单，两套历史矩阵与新矩阵，故障、模型重放、干净副本及解压复验。见 joint.json 与 [归档复验日志](artifacts/round3/archive-check.txt) |

## 逐项验收

| 门槛 | 结果 | 实测与证据 |
|---|---|---|
| R0 | PASS | 基线原样保全。只读清点 623 条，剔除 485 条 plain。138 条候选，40 条启用 U。规划拒绝 0，分派 0。见 planning、before-frozen.json、after-frozen.json |
| R1 | PASS | P 72/72，x0 是 P1、P6 的原始最优图。P2、P7 保持外部要求。T19、T20 恢复空域语义。见 new/P/summary.json、source-checks.json |
| R2 | PASS | V1 241/241，第二轮 327/327，旧 58+27 图一致。135 项 JVM 与 25 项 Python 全通过。旧入口和故障路径见 entry.log、entry3/summary.json 与 faults |
| R3 | PASS | G 42/42，T 224/224，Z 32/32。32 个有效 T 问题中 22 个有解，10 个无解。Z 合计 20 次 INVALID_INPUT、12 次 UNSUPPORTED，零求解轮次。见 new/G、new/TZ |
| R4 | PASS | 外部 G/P/T 分别 136、24、156 图，共 316 图无差异。145 张扩展图含 8 张 Robot 适配图。独立种子 19873123 枚举 1,080 张图，42 个 b 前缀，206 个可行等价类。旧三种子生成 60 个问题、180 个参考前缀。见 templates、random3、random |
| R5 | PASS | 新 88、旧 167 份 guided 证书。四份旧错和五种新篡改均被拒绝。旧检查器还拒绝五类篡改。三批决定模型重放 3,930 份，辅助导出 2,226 份，均无差异。见 audit.log、rejected.json、study、各 replay 目录 |
| R6 | PASS | [英文合稿](paper-round3/main.pdf) 11 页、[独立补充](theory/extensions.pdf) 12 页。渲染逐页检查，重新编译与发布文件逐页像素摘要相同。见 pdf、../pages.json。文献库有 15 条出版字段提示，未发现未解析引用、缺字或溢出 |
| R7 | PASS | 220 项源码和稿件、冻结路径、实际类和运行依赖在联合运行前后一致。90 个变更文件的二进制补丁在干净基线上可应用。重新构建、关键求解与解压重验均通过。见 ../final/application.json、../final/proof/run.log 和公开复验日志 |

### 旧行为与当前实测

以 Macro、guided、样本商 on、both、enhanced 为统一配置。表中 S 表示 STATIC_UNSAT，E 表示 GUIDED_EXHAUSTED。方括号表示 OPTIMAL 的完整优先级向量。无解和不支持都没有向量或见证，不支持也没有证书。旧记录位于 `../baseline/before-编号`，新记录位于 `new/P` 或 `new/TZ` 下对应 `编号-macro-guided-on`。逐条原式和各轮目标见 [机器记录](acceptance-round3.json)。

| 输入 | 旧判定、见证、证书 | 新判定、见证、证书 | 原始语义依据 |
|---|---|---|---|
| P1、P4 | UNSAT S | [1] x0 E | 非 AP 域空，and 和 && 都在量词体内 |
| P2 | UNSAT S | UNSAT S | F 根在括号外，规模 1 不足 |
| P6 | [2] F(x0) E | [1] x0 E | x0 可分样本且无算子。旧 query-1.als 错误排除大小 1 |
| P7 | [2] F(x0) E | [2] F(x0) E | 独立 F 根生效 |
| P8 | UNSAT E | UNSAT E | x0 结构由假改真，样本要求反向分类。Neg 根违反被激活的 F 根 |
| P9 | UNSAT S | [1] x0 E | 算子域空时计数等式不激活 |
| P10 | [2] F(x0) E | [1] x0 E | 规模 1 已可行，F 计数不提供无条件下界 |
| P11 | UNSAT E | UNSAT E | x0 结构真而样本假。Neg 根激活 F 计数等式却不满足 |
| P12 | UNSAT S | UNSAT E | 独立 F 根使非 AP 域非空，触发 F 数为零的矛盾 |
| T08 | UNSUPPORTED | [2,4] G(F(F(x0))) E | 先最多 F。出现 F 必须有 G 根，B=4 最多两个 F |
| T13 | UNSUPPORTED | [3] Neg(F(x0)) E | 必须一个 F，负向分类需要 Neg，量词只要求 Neg 根，没有 NNF |
| T19、T20 | UNSAT S | [1] x0 E | CNF 的 Or 域或 DNF 的 And 域为空，内部根条件真 |
| T21、T22 | UNSAT S | UNSAT E | 独立根分别使 Or 或 And 域非空，内部又要求相反根 |
| T26 | UNSUPPORTED | [1,3] F(Until(x0,x0)) E | b=0 得 [0,1]，b=1 严格改善，b=2 排除进一步改善。两个端口共享 x0 |

原版最小 T 子集 0/42，GP 组 160 个结构中 7 个有差异。修复版从补丁干净构建后同一最小子集 42/42，另做 9 个 guided 关键对照，完整 316 图无差异。该子集的 complete=false 仅表示外部工具按选择运行。全量 T/Z 为 256/256、complete=true。两个结果分别归档。

### 模型与调用

| 组 | 入口调用 | OPTIMAL | UNSAT | INVALID_INPUT | UNSUPPORTED | 有记录的 SAT/UNSAT 模型 |
|---|---:|---:|---:|---:|---:|---:|
| V1 | 241 | 195 | 34 | 10 | 2 | 1,134 |
| 第二轮 | 327 | 234 | 81 | 8 | 4 | 2,186 |
| G | 42 | 42 | 0 | 0 | 0 | 133 |
| P | 72 | 42 | 30 | 0 | 0 | 72 |
| T/Z | 256 | 154 | 70 | 20 | 12 | 405 |
| 合计 | 938 | 667 | 215 | 38 | 18 | 3,930 |

这些是配置调用和模型次数。Tiny 提交枚举记录，静态冲突和非法输入没有实际判定模型。辅助重放包含 2,186 份有后端结论的判定、30 份历史范围模型、8 份导出、1 份诊断导出及 1 份故障注入导出。后两份只验证可重新求解，未用其补发证书。JUnit 另存 187 份实例化导出，含 6 份别名，另有一个保留 %d 的未实例化模板。独立复验不将别名计成新调用。

36 组定向生成输入共 144 次四方决策，20 个有解、16 个无解，另检查 11 个组合轮廓、12 个边界、24 个非法或不支持输入。12 个 strong Until 问题均由四条路径实际验证。两层商的故障测试覆盖存在位 F 与 F!!、词首 GF 与 FGF、计数 F 与 FF。每对仅删除指定坐标就发生同键异真值。

复用对照每种配置 23 轮。off 和 catalog 各 100 次调用，delta 与 both 各 70 次。每个开启 DELTA 的配置均有 6 次 SAT 和 5 次 UNSAT。T26 在第二轮放开旧锁重求，第三轮复核继承。classic 和 enhanced 的成对对照分别覆盖 19 与 11 轮。SMT fresh 和 incremental 各 43 轮，栈分别为 639/639 与 824/824。新请求不复用旧上下文，增长后缩小、未知、超时、解码失败、派发前和锁定前异常均有测试。没有预热、计时重复或性能推断。

## 证明范围和拒绝行为

核心恒等式为全称域非空时闭合后件必须成立，空域时整个全称式成立。依赖变量的谓词留在域内。对来源树归纳可得原始硬约束和编译后条件双向等价，同一图同一绑定的优先级向量不变。私链上截断加法可结合，虚根首字母和非空位确定根测试。活跃锚点与私链合计提供标签观察，目标计数精确。共享对象只付一次规模成本。收缩和展开保留二元数、样本分类和所有前置目标。最短代表可以缩短非最优图。若严格缩短了原最优图，展开将给出更好的原解，矛盾。

必要区间仅从无条件要求推出。同标签下界取最大，跨标签求和。每个非根至少一个入端口，故二元数至少为必要 AP 数减一。固定域按方向搜索单调阈值并锁定，末级只对规模给上界。所有高层达到全局乐观值且当前规模不大于未搜索域下界才可提前结束。旧域已证优时严格改善必在新增二元区间。未知和异常均不得证明无解或最优。详见 [理论源文件](theory/extensions.tex)。

适用于非空、根可达、有类型和有序的有限 DAG，要求足够的作用域与整数宽度、完整目录、总转移和精确决定。fixed 仅证明其指定子域。样本商只保证规范化样本形状上的任意输入向量。未扩展到通用 Alloy、任意自由关系、任意嵌套量词、一般析取、不完整轮廓、任意不可达对象或精确规模下界。Z01、02、05、06、07 属输入错误。Z03、04、08 合法但超出片段。所有拒绝均无 DAG、无目标、无轮次、无证书。

## 实际命令

下列环境变量的可移植设定见 [复现说明](REPRODUCING.md)。基线脚本只在 a7836ff 的空输出环境执行一次。全部实际阶段参数、工作目录与退出码保存在 commands、joint.json、各子调用 command.json、外部 *.command 和日志。归档中的机器工作区与用户主目录改成通用路径。

```bash
python3 -B scripts/validate_round3.py --v1 "$V1" --r2 "$R2" --kit "$KIT" \
  --profile correctness-constrained --output "$E/joint-02"
python3 -B "$E/exported.py" "$E/joint-02"
python3 -B "$E/independent-records.py" "$KIT" "$E/joint-02/new" "$E/joint-02/independent-records.json"
python3 -B "$E/coverage.py" "$E/joint-02"
bash "$E/clean.sh" "$E/final"
bash artifacts/round3/verify-archives.sh
```

上面是当次路径记录。复现请使用新目录，避免写入已归档输入。补丁准备步骤使用 Windows Python 的 `python -B pack_patch.py final`，在临时 Git 索引中生成 full-index 二进制差异，基线解包后运行 git apply --check、git apply 和逐文件摘要比对。ACM 模板保留原字节，首次在无新属性的基线上应用会提示模板行尾空格，变更树 git diff --check 通过。已保留论文原件、第二轮合稿、原版 ATLAS、历史数据、旧结果和实际外部真值。
