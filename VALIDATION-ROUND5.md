# 第五轮联合验收报告

实验对象是 [5efcd86](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/5efcd86192264320db795d7a2848b2268fecf938)。固定前版为 1372871，原版 ATLAS 为 e0cd7f8，AlloyMax 1.0.3 的 SHA-256 为 724cd5ed894e8ea2df773654db143fbe13144acd42bda2ed0cf833af72c7ec22。下文 J 指向解包后的 `round5-evidence/joint-05`，C 指向 `round5-evidence/clean05/proof`。数值取自本次运行。随附 [可复算清单](acceptance-round5.json)、[运行命令](REPRODUCING.md)、[分卷与归档复验](artifacts/round5/README.md)、[开发记录](docs/round5-progress.md)、[完整反例表](docs/round5-counterexamples.md)、[迁移与前缀](spec/round5/migration.md)。

## 逐项门槛

| 项目 | 验证内容 | 原始证据 |
|---|---|---|
| R0 | 提交、依赖和外部包冻结。623 项仅核对来源，138 项另查类型、计费、见证与独立下界。原始任务求解 0，plain 求解 0，性能分派 0 | J/before.json 与 after.json、previous/runtime-before.json 与 runtime-after.json、inventory、external.log、[静态证明](spec/round5/originals.md) |
| R1 | 文法、数学语义、初始义务和 P01–P14 先提交，独立检查器早于生产实现。EQ 回访先补定义、义务、证明和拒绝器，再修生产代码 | J/before.json 的 ancestry、[阶段](spec/round5/stages)、[依赖表](spec/round5/dependencies.md)、clean05/history.txt、s3 |
| R2 | 两种读源器逐项比较。33 对正反图，含空域、词法、根名与组合规则。保留所有历史配置 | [图 5 对照](spec/round5/coverage.md)、J/edge.log、release/fixed.json、release/cross.json |
| R3 | 原生 34 步及 3 条停止后的命令。26 SAT、10 UNSAT、1 语法错误。有效命令的 577 个签名分配全匹配。原生目标差异保留原始日志 | J/native、native.log、grades.log、independent05/allocation.json、open5b.log 的 9 条 OpenWBO 对照 |
| R4 | 每次替换都有原词、两级代表、观察及形状的独立验证。保留实例级可寻址边界、混合压缩、精确展开 | J/release/run 的 observation-plan.json、representative-proof.json、explicit-regions.json、independent05/deletions.json |
| R5 | 主矩阵 guided 332、full 749、adaptive 106、fixed 840。DELTA 改善 9、继承 61。另有 8 次超出有效上界的冗余数值前缀检查 | J/release/schedule.json、verified.jsonl、各 scope 下的 bounds.json 和逐轮目录、prefixes05 |
| R6 | 29 项逐题检查，23 有最优解、5 无解、1 词法拒绝。28 项有效输入的 23,590 张编号图及 91 个数值前缀，四引擎共 364 项逐前缀对照。另生成 186 项，包括 seed 550192 的 32 项 | J/independent.json、release/inputs、entries、[输入迁移表](spec/round5/migration.md) |
| R7 | 原有 56 项、额外 6 项跨模型注入、30 项新变异均被拒。独立检查每次决定的结构和答案。失败控制无虚假证书 | J/previous/attacks、legacy-attacks、release/mutations、release/failure、attribution、recompiled.json |
| R8 | 原四套矩阵 1,323 项，固定图 85、316、145、220。核对真实模型重放、失败、锁定和累计计费 | J/previous/joint.json、previous/certificates、各 replay 目录、release/replay.jsonl、[独立台账脚本](spec/round5/recheck/ledger.py) |
| R9 | 干净基线应用补丁核对 112 个变更及 2,589 个实测文件。C 重新构建和运行。独立证明 14 页，英文合稿 12 页。归档解包及复验结果由随包的外置记录给出 | clean05/application.json、C/run.log、pages.json、[证明](theory/round5/extensions.pdf)、[论文](paper-round5/main.pdf)、[归档复验](artifacts/round5/archive-check.txt) |

## 原始结果与计数口径

| 配置 | OPTIMAL | SAT | UNSAT | INVALID_INPUT | UNSUPPORTED | 配置数 | 符号决定重放 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 第一轮 | 195 | 0 | 34 | 10 | 2 | 241 | 1,134 |
| 第二轮 | 234 | 0 | 81 | 8 | 4 | 327 | 2,186 |
| 第三轮 | 238 | 0 | 100 | 20 | 12 | 370 | 610 |
| 第四轮 | 301 | 0 | 84 | 0 | 0 | 385 | 773 |
| 前版机制回归 | 418 | 0 | 70 | 20 | 8 | 516 | 1,922 |
| L4 四例迁移 | 12 | 0 | 0 | 4 | 0 | 16 | 50 |
| 第五轮主矩阵 | 1,416 | 16 | 423 | 160 | 12 | 2,027 | 4,233 |
| 额外数值前缀 | 8 | 0 | 0 | 0 | 0 | 8 | 25 |

* 第五轮主矩阵有 2,019 个 release 配置，另 8 个 paper-cost。按执行引擎为 Macro 691、ATLAS-B 446、独立邻接 SMT 448、Tiny 442。前端拒绝 172 项，后端调用均为零。其余配置完成 4,642 次实际决定，其中 409 次是 Tiny 枚举。末轮累计 3,921 次，另有独立文本目标核对 8 次。额外 8 项使用 27 次决定。46,444 是 172 项合法输入上的图赋值总数，另有 33 对固定图。不能将图赋值数当成运行数。干净副本的运行不重复计入这些配置。
* L4 详细审计的 2,283 条记录含四套矩阵、516 项机制检查和其他入口。1,655 个最优、502 个无解、38 个超出语言、85 个非法和 3 个强制超时。2,157 条正负结论均独立穷举，涉及 2,700 个搜索轮次和 8,606 个符号决定。另有 6 个直接入口，其中 K02 的三条路径产生 21 个决定。历史的 4,703 恰好与本次四套矩阵的模型数相同，由各组重新求和得到。旧辅助目录另重放 2,224 个文件，第四轮故障目录 9 个。包括辅助、发射、故障及迁移，历史路径共 8,908 个重放文件。对同一文件的归因及穷举检查不另计重放。
* 旧故障和边界用例共有 4 次 TIMEOUT、5 次 UNKNOWN、4 次 ERROR、3 次 VERIFICATION_FAILED。上述 3 次强制超时在内。新故障用例各一次真实限时、Z3 资源 UNKNOWN、内存保护 CAPACITY、解码注入 INVALID_MODEL，另有文件不存在和污染栈两次 BACKEND_ERROR。5 个故障模型单独重放用于诊断。所有配置预期外失败 0，必跑项跳过 0。原生工具自身报错见单独日志。中途废弃的 4 次联合尝试在实施记录中保留，均未计为通过。
* 干净重建复核 139 项 JVM、8 项第四轮 Python、12 个 strong Until 对照、旧矩阵的 127 项子集、220 张固定图及 56 项破坏测试，另重放 217 和 121 个文件。新矩阵 2,027 项及 8 项额外数值前缀全部复跑。旧矩阵的完整运行见 J。没有声称 C 重复执行了全部 1,323 项。

## 判据与边界

**语义。** L4 只给根可达 DAG 计点，使用输入 B，保留历史软身份、允许零命中和末级 min-size。release 在固定的最终请求 n+q 上分配全图。必需的互异单例会提升签名或父域容量，未使用的 AP 也占对象。硬名可不在根下。默认 minsome 要求全图边并集非空并最小化不同有序对。左右相同只算一条边，按角色的保留项仍可计两项。maxsome 同样要求激活后非空。softno 允许空，soft fact 按顶层合取的布尔得分累计。同级有符号相加，高优先级优先，最后按实际存在的级锁定。atlas-paper-cost 只替换默认项。四位源整数与无界计费不同。非法与超语言输入在调度前停止，后端失败、超时、容量耗尽、UNKNOWN、解码或验证失败均不给无解或最优认证。L4 仍按既有枚举值返回 ERROR 或 VERIFICATION_FAILED 等状态。

**判例。** M0 中 F0 唯一指向 x0，最大化项却要求非空命中指向 x1 的边，故不可行。M1 改为命中 x0，只有一条必需边，得 [1,1]。L4 各为 [0,2]、[1,2]。E0 的唯一 AP 无出边，无法满足默认非空。E1 允许外部 F 提供一条边，得 [1]。paper-cost 两题均为 [0]。B0 在请求 3 下必须分配两个 AP 和两个硬 F，有效上界 4，F0→F1→x0 达到 [2]。B1 没有该提升，容量不足。R0 的有效上界为 5，两个具名 F 中恰有一个可达，保留两对已达上界，And0 的两个不同目标和两个 F 共四条边，得 [2,4]。S07 的不可达 G0 仍指向内层 F，根下有两条边，计入外部边共 [3]。完整图和目标各分量均保存在 result.json 中。

**代表覆盖。** 编译器先扫描全部消费者，含保护条件和软项。私有链按位置作等长替换。完整词生成完才允许删除。第一层要求首标签、空性、长度、所有被观察频次和无限词正规描述符相同。第二层比较规范化形状上所有孩子向量及全部起始位置。所有非时间观察继续有效。较长形状用字面键，宽度四只限制一块。无证明的邻接及任意关联逐点展开。外部、具名、共享和跨边界位置可寻址。没有要求用户另证封闭性。

在 macro 的单点环上，FGG 先映到 FFG，再映到 FFF，目录 31→21→9。frequency 观察 F 次数，目录 31→29→21，同一时间类须保留多个不同频次的代表。adjacency 观察直接关联，只有空连接和两个单位置选项。hybrid 中槽位 3、2 形成 FF 私有块，位置 1 是跨界目标，0、1、4 均显式。EQ 反例检出了单例等式与包含关系不同，修复后 FG 保留。所有删除均可逐行复算。见 [反例分析](docs/round5-counterexamples.md) 与 [实现映射](spec/round5/implementation.tsv)。

**定理范围。** P01–P14 保证在定义的有类型图程序、固定样本和有限域上，每个可生成的可行性、锁定、阈值与改善查询双向等价。假定资源足够且决定准确，full、adaptive 及 Macro guided 得到所报全域的最优见证或精确无解。无目标时只声称可行性。fixed 只认证请求前缀，first-sat 只认证首个可行作用域。扩大作用域必须重置。剪枝按可达点数的边下界及整级向量，旧版全可达、末级点数支配、仅按根计槽和跨不同作用域直接继承的推断不适用于新域。strong Until 要求有限首次访问中真实的右侧见证。完整证明、条件和旧引理迁移见 [proof-map](proof-map.md)。

**信任边界。** 另一套源码解析、逐图解释和编号图穷举不读取求解器 IR。Macro 使用原生私有块选择，ATLAS-B 使用显式拓扑对象，SMT 使用独立邻接和递推，Tiny 枚举。三个符号后端的实发文件均整模复核，包括统一添加的冗余真条件。检查器独立重建查询与序列化，信任共享的有限实例化库，L4 完整归因还需受信 JVM 或 Z3 模板环境。单独复制的旧检查器标记为 unverified-detached。有限小域独立排除了每个不可能的阈值或前缀。超出独立穷举时，结论依赖编码与求解器，没有通用 DRAT/LRAT。原版短序列、重复软项和 SAT4J 非单位软子句的实际差异仍可复现。未修改原版或将异常当作无解。语言、身份和参数边界见 [规范](spec/round5/language.md)。

**数据与工业接口。** 485 个 plain 文件只读哈希。138 个原始约束输入使用 2,921 条正样本和 2,735 条负样本复核给定完整图，尤其保留 39 个后件弱化实例化简前的 And0。没有将复核写为学习器成功。两状态合成模型与 [公开训练模型 m217](spec/round5/rers/README.md) 各检查合法正负循环，弱 Until 与 Release 在长度一至五的全部双命题套索上共复核 60,680 个位置。未开展正式性能评测或工业规模实验。
