# 跨轮增量求解的接口与证据

## 结论与可重现实验

本版 MacroATLAS 在请求内部复用编译目录，并用严格改进查询复用已证明的最优性。每个实际 Alloy 决策使用一次新的翻译和求解。独立 Python SMT 另有跨轮保持的 Z3 求解器实例。两者的耗时、次数、证据分开报告。

从仓库根目录执行以下命令。R2 指向解压后含 START.md 的外部目录。联合验收将对应输出存为 sessions.log 和 interfaces.log。

```sh
JAR="$PWD/lib/AlloyMax-1.0.3.jar"
java -cp "$JAR" "$R2/checks/SessionProbe.java"
javap -classpath "$JAR" -public \
  edu.mit.csail.sdg.translator.TranslateAlloyToKodkod \
  edu.mit.csail.sdg.translator.A4Solution kodkod.engine.IncrementalSolver \
  org.sat4j.specs.ISolver org.sat4j.specs.IProblem
```

使用随仓库 JAR 的实验输出如下。

```text
Kodkod IncrementalSolver: SAT -> UNSAT -> rejected next solve. Fresh base: SAT.
SAT4J temporary assumptions, same instance: UNSAT -> SAT -> UNSAT.
```

第一个探针在同一元关系上依次要求非空和空，随后尝试加入真公式。第一次约束仍在，冲突后继续调用被拒绝。重建基础公式可以再次满足。同理，永久加入 k≤0 再加入 k≤1 仍然只允许 k=0。第二个探针在同一 SAT4J 实例用临时假设改变判定。这两项试验只检验接口行为。

## 当前模型为何逐次翻译

AlloyDecisions.solve 先生成硬条件和 score 函数，再按探测加入锁、阈值或 DELTA。CompUtil 每次解析独立源，TranslateAlloyToKodkod.execute_command 接受 reporter、签名、命令和选项，返回 A4Solution。公开的 satisfiable、eval、next、writeXML 可以判断、读值和枚举。next 继续同一命令，不能撤销其中的事实。当前公开调用链没有把可复用的 CNF 变量编号、可变假设集合和从新赋值恢复 A4Solution 的稳定映射一起交给调用方。即使两个源里的槽名相同，重新翻译、对称消除和不同作用域也可能改变变量。直接跨轮使用上一轮的 atom 编号缺乏语义保证。

## 若以后引入持久 SAT 会话

一种可研究的编译方式是固定最大槽数、全部端口和标签、成本单位、作用域、整数位宽、样本位置及确定的状态编号。一次生成基础 CNF，存储关系元组和分数位到文字的双向映射。给每个候选上界、锁和阈值引入激活文字并用蕴含控制子句。在同一 SAT4J 实例逐次传入正、负假设，显式停用全部旧锁、旧 b 和 DELTA，检查没有无条件保留的临时限制。SAT 时用稳定映射恢复图和估值，重算所有分数。每次查询都应与独立 Alloy 重建对照，覆盖小到大再回小、冲突后复用、位宽边界和异常退出。固定最大槽会在最小轮也承担最大二元域的端口、关系、采样和对称约束成本。是否值得使用取决于跨轮工作量与一次编译的成本，目前没有这一级别的性能结论。

## 本版三个机制

- PreparedMacroData 按请求保存规范化样本、后继、未来集合、状态注册与目录。MacroSession 在实际创建和取用时计数。每个 b 另建视图、槽、模型和解码对象。目录摘要仅用于核对复用，不作跨请求键。
- DELTA 只在上轮有精确见证时启用。排除用一份新模型指向旧证明，旧图重新检查。改善只提供起点，此后锁从空表建立。完整 B 域始终可用。遇到失败不会沿用旧证书。
- Session 在 incremental 下按精确规模 n 保留 Z3 实例。永久部分使用 K0，轮次帧加入 b，阈值帧加入锁与比较，分别在 finally 弹出。单次 check 的文件可独立重放。fresh 在轮内按 n 缓存，在轮间重建。

配对原始记录和聚合见联合证据的 study/pairs.json、study/K03.json、study/K14.json 和 study/summary.json。每个重复样本先预热一次，再轮换四种配置各测三次。报告中位数、绝对中位差及极值。每次是独立进程，预热只能减少文件系统等启动干扰。解释及负例见 [验收报告](../VALIDATION-ROUND2.md)。
