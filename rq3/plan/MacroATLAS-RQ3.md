# MacroATLAS RQ3 消融实验实施指引

**给代码大模型的执行任务 · 版本 1.0 · 只执行 Base → Base+A → Full**

请完成实验专用副本、数学证明、冻结、一次正式批次、离线核验、结果复算和交付。保持生产算法与论文原样。这里给出的数字属于输入规模、环境、预算或源码静态推论，尚无本轮实测成绩。不得把预期收益写成结果。

## 0　先读这页

**RQ3 要回答的问题**　在相同的原始学习问题、精确求解内核和资源预算下，约束引导的渐进式物化能带来多少收益？在此基础上，跨前缀证明复用能再带来多少收益？分别通过什么途径产生收益或增加开销？

| 展示名称 | 清单中的 arm | A　约束引导的渐进式物化 | B　跨前缀证明复用 | 每题的精确搜索 |
|---|---|---|---|---|
| Base | `BASE` | 关 | 关 | 原始最终域一次完整物化。在这个域内完成可行性判定和逐级证优 |
| Base+A | `A_ONLY` | 开 | 关 | 从静态起点逐步扩大。每次对整个当前前缀从头证优，独立判断能否停止 |
| Full | `FULL` | 开 | 开 | 原样执行 RQ2 的 MacroATLAS。允许使用先前前缀的证明 |

A 合并此前的 M1、M2。它包括静态结构及目标推理、起始规模、物理槽位渐进分配、当前前缀内部的目标界与剩余域安全排除。B 对应此前的 M3。它包括连续空前缀复用、动态下界加强、差集上的严格改善判定、最优性继承，以及把已证明的收益上界跨前缀传递。

1. **主对照一**为 Base 对 Base+A，估计 A 整体的效果。不能把整个差额单独归因于结构推理、物化或停止中的任一子步骤。
2. **主对照二**为 Base+A 对 Full，估计已经启用 A 时 B 的附加效果。B 需要至少一次扩张才有跨前缀使用机会。不要增加 Base+B、更多开关或独立子机制实验。
3. Base 与 Full 的差异只作同批总体描述。两项配对可能有不同的共同成功集合。不能相乘两组中位加速比，也不能推断独立主效应或交互效应。
4. 直接 CNF、增量 SAT4J、单前缀内复用、强 Until 电路、图表示和结果校验，全部为共同基础设施。三个配置都保留。

### 0.1　不可变的实验范围

- 只用 RQ2 原始 623 条 `.trace` 路径，485 条无附加约束、138 条受约束。不去重，不增删，不重写输入。每条路径每个配置一次，共 **1,869 次顶层学习调用**。内部查询次数由同一算法语义决定。
- Full 必须在本轮同批重跑。不得把历史 RQ2 时间拼入本轮，不得只跑上轮成功的任务，不能预读历史最优值、见证、耗时、失败原因用于任何搜索、调度或筛选。
- 不运行 ATLAS、Flie、LTLSketcher、SMT Oracle、枚举器、旧 MacroATLAS、下游任务或其他比较。禁止额外微题、冒烟求解、计时预热、探索性试跑、重复计时、补跑、参数扫描、二次求解式证书重放。允许只读解析、数学推导、构建、静态检查及对本批既有文件的离线复算。
- 不改正式算法、不改生产仓库里的求解入口、不加入生产参数、不改正式检查器、不改历史分支或论文。实验差异仅存在于两个隔离副本和外部驱动。原始运行失败也要交付。达到正收益不属于验收条件。
- 先完成第 3 节的证明和规则映射并冻结，再动两个实验副本。不得在看到任何正式结果后改实现、换分母、延长预算或改变失败分类。若发现真正的正确性问题，保留反证并按第 12 节处置。

### 0.2　推荐执行顺序

| 阶段 | 工作产物 | 解锁下一阶段的条件 |
|---|---|---|
| G0 | 版本、输入、三组顺序与环境清单 | 清单匹配，正式分派为零 |
| G1 | 数学定义、证明、源码对应表和只读审计设计 | 每个删改点都有替代不变量以及失败出口 |
| G2 | 两份外部补丁、未改的 Full、单一批处理驱动、离线检查器 | 白名单差异、源码和环境全部冻结，尚未启动学习 |
| G3 | 唯一正式批次 | 每个槽位一条启动记录、一份终态回执 |
| G4 | 语义、证明使用、计时和机制一致性核验 | 能区分算法失败、资源失败、证据缺失和协议错误 |
| G5 | 同一批次配对统计及机制解释 | 不删负结果，不将资源失败解释成时间倍数 |
| G6 | 可独立复算的交付 | 从归档只读复算，核对正式代码、论文、历史材料未变 |

## 1　固定代码、数据与计划

### 1.1　只认如下提交

| 简称 | 仓库与提交 | 用途 |
|---|---|---|
| SRC | [ChenKaichen-SCUT/MacroATLAS-new · 1169722](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/1169722c107ba96fe3da4db4e71b485c7cc479e7) | RQ2 的 M 源码、理论和运行时基线 |
| R12 | [同仓库结果提交 · 248d6ce](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/248d6cecc382fa2e4feea2257555d41de8ae2c44/rq12) | RQ2 的输入、机器、驱动、具体图解释器与计分口径 |
| DATA | [cmu-soda/ATLAS · e0cd7f8](https://github.com/cmu-soda/ATLAS/tree/e0cd7f88b309126421103d858617a0042138e39c/benchmark) | 只读原始 `benchmark/`，绝不启动 ATLAS |

`R12/rq12/plan/sources.json` 的 `m.commit` 固定为 SRC。`248d6ce` 是结果版本。禁止使用漂移的 `main` 选择生产代码。以下行号均以这两个固定快照为准，文件散列不一致先找回原版。

```bash
SRC=1169722c107ba96fe3da4db4e71b485c7cc479e7
R12=248d6cecc382fa2e4feea2257555d41de8ae2c44
DATA=e0cd7f88b309126421103d858617a0042138e39c
```

创建独立实验根目录。可从本地现有只读仓库用 `git archive` 或单独克隆检出这些提交。禁止在作者的正式工作树执行切换、重置、清理、覆盖或就地打补丁。导出时禁用换行转换。对冻结源码、结果工具和原文目录分别记录对象 ID 与 SHA-256。

### 1.2　输入和次序已经固定

附件中 `plan/tasks.csv` 为 R12 原清单的前八列原值，`plan/slots.csv` 为正式顺序，`plan/pins.json` 固定源码和 RQ2 工具的关键 Git blob，`plan/rq2-machine.json` 为 RQ2 机器文件原字节。先在附件根执行以下只读核对。第二条命令中的变量由你绑定到实际的只读快照，`R12_DIR` 指向包含 `rq12/` 的目录。

```bash
sha256sum -c SHA256SUMS
python3 -B verify_plan.py --source "$SRC_DIR" --rq12 "$R12_DIR" \
  --traces "$ATLAS_DIR/benchmark"
```

也可用 SRC 中的 `datasets/original/` 或 RQ2 私有原文归档恢复原始字节，要求逐题匹配相同的相对路径、字节数、Git blob 和 SHA-256。按题号暂存时统一命名为 `inputs/<task_id>/original.trace`。对传入隔离环境的实际文件再次核验。仅运行无参数 `verify_plan.py` 只能核对附件内部一致性，不能替代部署机的原文核验。

如只取得本文，按下面的确定性规则重建清单。R12 中 `rq12/plan/tasks.csv` 的 SHA-256 应为 `1b88c8ce66e885819cbf41482b02421bbed8c31ef62d29644b7a1d8af58acbc6`。

1. 保留 `task_id,track,family,relative_path,git_blob,bytes,original_sha256,objective`。数据有 623 个路径、621 个不同的 Git blob，603 个 `minE`、20 个 `maxR_minE`。不得把相同内容的不同路径折为一次调用。
2. 按 `SHA256(ASCII("RQ3/v1/" + relative_path))` 的十六进制字典序升序排列，碰撞时按 `task_id`。每题构成连续三格。分别维护两个 track 已排题数，取各自的数模 6 得到从零计的 `rotation`。
3. 令 0、1、2 依次代表 BASE、A_ONLY、FULL。六种顺序依次为 `012,120,201,021,210,102`。用本题的 rotation 选定顺序后，该 track 计数加一。受约束组每个配置在每个位置恰有 46 次，无附加约束组为 161 或 162 次。
4. 格号 `R3-0001` 至 `R3-1869`。列依次为 `slot_id,block,within,rotation,task_id,track,arm,tool,timeout_ms,original_sha256`，`block` 和 `within` 从 1 起。`tool` 恒为 `M`。`timeout_ms` 恒为 180000。UTF-8、无 BOM、普通 CSV 最小引用、LF 行尾，含末尾 LF。
5. 按 tasks、slots 顺序，两份派生 CSV 的 SHA-256 分别为 `606cc41d56c7cf38c110aed1f61702db1c1e3a9b20843bdf625d3efa31b7cc5f`、`e84ff8b4d27bae32cca19739f5c07261f6b1ac23dfde4c91f54f692dd495f9f4`。顺序和槽位不读取任何结果。家族、题号、计划中的目标类型绝不能传给学习器用于选择逻辑。

## 2　所有配置必须求解同一个数学问题

### 2.1　固定最终域

对原文 `I`，按 `frontend.split/load` 和 `domain.allocate` 一次性确定签名分配 `a`。此后任何前缀都传递这一份分配。独立侧使用 R12 的 `rq12/concrete/source.py::parse` 复算。

- 记原子命题数为 $n$。原文深度 $d$ 给出 $q=2^d-1$。原文若为方括号预算 `[q]` 则直接用 $q$。请求总作用域 $s=n+q$。必需具名算子按照别名归一化后有 $c$ 个不同基对象。
- 实际最终总容量 $s_{\rm eff}=\max(s,n+c)$，算子容量 $C=s_{\rm eff}-n$。保留原文逐签名上限、具名对象单例、别名绑定、注入性、所有 AP 和轨迹对象。不要用 `p["B"]`、原始深度或当前可达算子数代替 $C$。
- 记 $\mathcal F_s$ 为该最终分配中满足硬约束、样本和全部目标定义域条件的完整源图集合。$M(H)$ 统计全部非 AP，包括从根不可达的算子。$R_m=\{H\in\mathcal F_s:M(H)\le m\}$，物理宽度 $w=n+m$。有 $R_0\subseteq\dots\subseteq R_C=\mathcal F_s$。
- **物化 $m$ 个算子槽只表示最多可用 $m$ 个。** 末尾若干槽可以不激活。不要强制 $M=m$，不要强制根位于最后一个槽，不要附加全部节点都可达的约束。严禁按每轮宽度重算原始签名分配或修改输入预算。
- 按 RQ2 既有读入规则解释每条套索的环入口。保留原算子集合（含 U）、原始正负分类、允许的共享、左右顺序与同一孩子两次引用。不得删 AP、等长填充、折叠不可达分量、把公式重建为树后计费，或利用 `expected` 进行筛选、提界、提示、提前返回。

**原文兼容约定**　`frontend.split:53–85` 与 R12 `source.parse:93–108` 对原始不规则行已有处理。命题位数按第一项状态确定，后续单状态的位串依该宽度截取或右补零。省略环入口时取 0，等于轨迹长度时取最后位置。沿用 RQ2 规则并记录 `inv["changes"]`。保留每条轨迹自己的长度，不把多条轨迹填成相同时间长度，不在磁盘上改写原文。

### 2.2　目标方向与计费

记 $E=|l\cup r|$。一元算子贡献一条有向边，左右孩子相同的二元算子也只贡献一条。令 $D$ 为全图左右孩子不同的二元父节点数，则 $E=M+D$。默认 `minsome` 要求 $E\ge1$。若存在 `maxsome`，按原始表达式计算受保留关系，服从其激活和非空要求，保留值 $R$ 以关系集合的实际不同元组计数。全图边成本与根可达子图中的保留数分开计算。

| 清单目标 | 交付向量和方向 | 内部统一最大化的增益向量 $g$ |
|---|---|---|
| `minE` | `[E]`，`[MIN]` | $(-E)$ |
| `maxR_minE` | `[R,E]`，`[MAX,MIN]` | $(R,-E)$，先最大化保留，再最小化边数 |

所有比较使用完整有序向量。比较时，**高优先级保留值只要更高，即使多一条边也更优**。同优公式可有不同结构、节点编号与绑定，核验通过且完整目标相同即可。禁止用文本相同替代目标相同。

## 3　先提交证明，再生成实验补丁

先在独立实验目录写 `proof/contract.md`、`proof/derivation.md`、`proof/map.tsv`。冻结版本并记录时间与散列。映射的每行至少包含 `ID、命题、前提、推理、代码函数、读写状态、运行证据字段、失败出口`。代码完成后补上实际行号和散列，不改原命题。若证明发现定义需修正，在零学习调用时重新冻结并保存前一记录。

参考固定的 [完整搜索与 CNF 证明](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/1169722c107ba96fe3da4db4e71b485c7cc479e7/theory/single/closure.md) 及 [保留目标 B01–B12](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/1169722c107ba96fe3da4db4e71b485c7cc479e7/theory/retention/proof.md)。原文中的 B01–B12 是引理编号，和本实验因素 B 分开记。以下论证是实现必须达到的下限，不允许只写“沿用 Full 的正确性”。

### P1　物理模型与源图的双向对应

给定 $H\in R_m$，把 AP 固定在前 $n$ 位，按孩子先于父节点的拓扑顺序排入 **所有** 算子，余槽失活。共享对象只占一槽。按原图填类型、左右角色、根和身份，所有已用位置形成活动前缀。原分配不变，所以每条原约束及每个关系目标能在重命名下保持。反向由模型去除失活槽，保留每个活动节点、具名绑定和有序端口。端口只能指向较早的活动位置，因而恢复无环图。必须论证失活位置不会进入量化域、闭包或计分集合。

对子式按上述拓扑序归纳，样本上的真值向量保持。强 Until 要求存在有限的右件见证，在到达该见证之前左件逐位置为真。套索上只需考察从当前位置到首次重复之前的可达位置，右件永不成立时禁止循环自我满足。引用未改的 `encoding.operation/temporal` 与原证明，核对其适用前提。得到每个前缀的可行性与全向量双向保持，允许同一源图有多个编号表示。

### P2　精确判定以及同前缀增量隔离

令 $Q$ 为本次的纯可行、差集、保留层或锁定阈值谓词。必须说明已装载 CNF 配合本次 assumptions 可满足，当且仅当存在 $H\in R_m$ 满足 $Q$。保留每个定义门的等价编码。`APPEND` 只添加新门定义，对原赋值存在一致扩展。阈值和差集只进入本次 assumptions，不得成为后续硬约束。`REUSE` 要求同一会话、同一完整查询。`FALSE` 与 `LOAD_CONFLICT` 必须由可核验的常假假设或基础矛盾支持。超时和故障不能产生否定结论。

### P3　前缀内精确字典序优化

先取得当前域的一份可行见证。第 $i$ 层固定全部先前层的最优值，当前见证给出可达下端 $lo$，编码或经证明的界给出上端 $hi$。选择 $t=\lfloor(lo+hi+1)/2\rfloor$，在**整个当前前缀**询问已锁定层相等且 $g_i\ge t$。SAT 时用实际见证值推进下端，UNSAT 时上端改为 $t-1$。区间严格缩短，$lo=hi$ 且有见证时精确锁定。逐层归纳即可得到当前域的最优向量与至少一份达到它的真实见证。

`LEVEL` 即便接在 DELTA、CAPPED 或 REWARD 成功之后，也不能继承这些查询的临时谓词。高层直接锁定、跳过二分或用条件成本界缩小上端，都必须给出与当前已锁定高层一致的上界。无证据时保留普通二分。$lo>hi$ 表示实现或证明不一致，绝不能交换两端继续。

### P4　Base 的覆盖与最优性

只构造 $m=C$。由 P1，$R_C=\mathcal F_s$。第一次精确 `FEASIBLE` 否定就覆盖了整个原域。肯定时由 P2、P3 直接取得最终域最优见证。这里没有任何已排除的小前缀，空前缀标记固定为 $k=-1$。`row.hi` 由该目标层各正项的位数和真实计分上限得到，负项贡献至多为零。若唯一末层是非空默认边目标，可由 $E\ge1$ 将该层上端收紧至 $-1$。不允许使用结构推理或跨前缀信息。

### P5　Base+A 的静态起点与当前前缀

令 $(M_0,D_0,E_0)$ 是无条件静态下界。逐条确认它们只来自原任务必满足的条件。条件约束必须有激活证明，别名按真实对象处理，未知条件不提高下界。`impossible` 必须表示整个原域矛盾。否则 $M_0\le C$，$m_0=M_0$，所有小于 $m_0$ 的前缀由同一份静态证明排除。静态标志 $k_0=m_0-1$ 在**每轮都不变**。

对任意访问的 $m$，只用原输入、静态事实与当前会话重新求解 $R_m$。不需要知道前一轮是否无解或前一最优向量是什么。若局部保留层启用，证明每个 $t$ 的条件价格确为下界，受限 `CAPPED` 的阴性通常只排除了该成本切片。必须补问无此成本限制的 `REWARD`，除非具备第 6.3 节的完整投影证明。若所有层尝试落空，仍由无额外限制的 `FEASIBLE` 定案。只有证明更高收益均不可达，才能直接锁住收益层。

### P6　剩余域排除、进展与 Base+A 完备性

在已完整求解 $R_m$ 后，尚未覆盖的集合为 $X_m=\{H\in\mathcal F_s:M(H)>m\}$。对 $X_m$ 有

$$
 \mu=\max(M_0,m+1,k_0+1),\qquad
 E\ge L_E=\max(E_0,\mu+D_0).
$$

默认单目标的剩余增益上界为 $-L_E$。纯保留目标存在全域收益上界 $T$ 时，令 $L_E(T)$ 为达到该收益所必需的条件成本下界，则 $(T,-L_E(T))$ 为剩余域的字典序上界。证明需分两种情况。若实际收益低于 $T$，第一维已经分出次序。若达到 $T$，才使用价格下界。绝不能把只对最高收益成立的成本界施加给全部低收益解。计算剩余域时使用全域 $C$ 的收益上限，不能用当前 $m$ 的上限。

- `EMPTY` 仅在 $m=C$ 或已证根本不存在更多活动对象时成立。此时当前前缀结论覆盖全域。
- `BOUND` 要求当前域已证优且有见证 $g^\star_m$，同时已证 $\forall H\in X_m,\ g(H)\le_{\rm lex} U_X\le_{\rm lex}g^\star_m$。等号可停，因为只要求一份最优见证。无见证时不能用 BOUND 报 UNSAT。
- 其余均为 `OPEN`。按冻结规则 $m\leftarrow m+1$。决定比较所需的分量未知时继续。先前某一维已经严格小于当前最优时，后继维无须用于比较。

若未提前停止，自然数 $C-m$ 严格下降，最终到达 $R_C$。结合 P3、P5，Base+A 即使忘记一切跨前缀结论，仍有全域可行性、完备性与最优性保证。

### P7　Full 的复用归纳

设 $m'<m$ 是上一已闭合前缀。差集恰为 $R_m\cap\{M>m'\}$。分三类证明。

1. $R_{m'}$ 已完整证空，`EXTEND` 检查差集即可判定当前可行性。差集也完整证空才能把连续空前缀边界推进至 $m$。一般的目标不可改善与前缀为空是两个命题。
2. 已有达到旧最优 $v$ 的图。新差集中的 `DELTA` 谓词为 $M>m'\land g>_{\rm lex}v$。若否定，旧图仍在 $R_m$，旧域与差集都没有更优点。重新核对旧图和来源后可继承 $v$。这里不增加 $k$。
3. 严格改善查询肯定只给出较优种子。应以 P3 在 $R_m$ 上重新证优，或者对已经由层穷尽和取界共同证明的层进行精确锁定。不得直接接受首个改善点。

额外验证饱和层传递的全部前提、证明来源和适用范围。对有见证的前缀，动态 $k$ 必须严格小于其活动算子数。Full 的停止和进展沿用 P6，其中 $k_0$ 可用已证连续空边界 $k$ 代替。

### P8　最终定理及资源界限

对每个配置分别给出以下结论。在固定原始语义和最终作用域、充分位宽与正确实例化、容量可容纳所需模型、每次判定精确终止、时间与内存充足的前提下，返回 UNSAT 当且仅当原域为空。若原域非空，算法能交付源语义可行且完整目标向量字典序最优的见证。由此两种配置在同一题均正确完成时应有相同的最优向量。

**要区分抽象算法与带硬上限的实现。** 完整物化可能被代码内的固定阈值直接拒绝。即使提供更长时间，这一保护仍会生效。此时具体实现只能返回容量失败，不能声称该输入已作完备判定。三组共同依赖底层翻译与 SAT4J 的准确性。可行图复算、日志一致以及多组同值都不能独立证明一般规模的 SAT 否定。本轮不追加 RQ1 的求解工作。

## 4　函数级改动边界

以下路径除 `scripts/` 外，均相对于 [SRC/method/release](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/1169722c107ba96fe3da4db4e71b485c7cc479e7/method/release)。先读 [search.py](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/1169722c107ba96fe3da4db4e71b485c7cc479e7/method/release/search.py#L412-L483)，用函数名、源码行号和 Git blob 三方定位。新源码行号另记映射表。

### 4.1　构建与隔离

在与 RQ2 相同的构建环境对 SRC 执行 `sh scripts/build.sh`，或核实使用原封存的同版构建。构建脚本的 `--help` 不求解任务。用同一份运行时、class、JAR、启动器生成三个互不写穿的只读运行树。不得通过可写硬链接编辑源文件。所有缓存和输出在运行树之外。

- `FULL` 的正式入口、求解代码、运行时均保持原样。两个实验副本从同一 SRC 分别生成，**每份补丁仅允许改副本中的 `method/release/search.py`**。实验外层驱动、检查器和统计工具存放在运行树外。不要把三种行为写成生产参数或通过未登记的环境变量切换。
- `Run.__init__` 第 89–107 行在两个副本内分别给 `command.protocol` 设置固定的 `rq3-base-v1`、`rq3-a-only-v1`。保留其余语义、引擎和超时字段。Full 保持 `prefix-cnf-4-retention`。三者均沿用 `build_id` 第 35–37 行的真实计算。外层再绑定本次源码清单、补丁、class、JAR、原文和回执。禁止把实验副本证书伪装成正式协议或放宽正式检查器。
- 尽量复用冻结实现中的 `Run.begin_prefix/decide/lex/exchange/check_sat`。保留所有原有断言及证据强度。若某个断言依赖删除的机制，应写出等强的替代不变量。每处变更列出 P1–P8 依据。禁止为了降低时间删除见证核验、日志、监视器、清理或计时。
- 两个副本都保留原始数据读取、`command.json`、`request.json`、`input.trace`、分阶段时间、`manifest.json`、`goals.json`、查询、事件、意图、分步结果、根结果和 `end.json`。无某类推理时用明确的 `not_used` 记录，禁止虚构证明树。不在计时区内给某一组添加额外离线分析。

### 4.2　共享代码核对表

| 文件和原行号 | 函数与职责 | 实验约束 |
|---|---|---|
| `scripts/solve_extensions.py:12–36` | `main`，参数、唯一入口及退出码 | 三组相同，不加 `--ablation` |
| `frontend.py:53,296,504–513`、`domain.py:8–42,50,95` | `identities, load, allocate, normalize, verify` | 原文、身份、作用域与全图核验一致 |
| `encoding.py:16–36,39,71–137` | `bind, operation, slots, temporal, construct, recover` | 保持作用域、端口、共享、时间电路和恢复逻辑 |
| `relations.py:80–155,169–242` | `Program.__init__, credit, register, eval` | 所有硬约束、非空约束、目标项、方向、计数位必须保留 |
| `relations.py:252–310` | `measures, restrict_reward, query_literals` | 不改这些函数，只改变调用者合法提交的谓词 |
| `rectangles.py:5–22`、`encoding.py:111–121` | `limits, start, layout, construct` | 物理容量保护和建模方式相同，Base 只改变起始参数 |
| `search.py:134–216,217–252` | `segment, exchange, begin_prefix` | 每个前缀独立装载，保留原有 CNF 校验与 SAT4J 会话管理 |
| `search.py:254–344` | `check_sat, decide` | 活动区间、目标、投影、assumptions、原图、完整向量核验一致 |
| `gates.py`、`backends.py::Worker`、`scripts/ReleaseSolver.java` | CNF、传输、SAT4J | 三组字节相同，禁止换后端、改选项或引入 Alloy 回退 |

### 4.3　允许发生差异的位置

| 搜索位置 | Base | Base+A | Full |
|---|---|---|---|
| `Run.execute:412–423` | 原样 | 原样 | 原样 |
| `424–435` 构造界和起点 | 中性描述，$m=C,k=-1$ | 原静态推理，保存不变快照 | 原样 |
| `begin_prefix:233–237` | 由真实目标注册中性层，保留优先级核对 | 原样 | 原样 |
| `first:346–375` | 直接 FEASIBLE | 所有局部层以 FEASIBLE 为基础 | 原样 |
| `lex:377–403` | 中性上界加通用二分 | 原局部层与条件价格，仅用本轮证据 | 原样 |
| `execute:436–456` | 一次求解 | 每轮清空上轮可用状态，禁止继承 | 原样 |
| `457–483` 负判定、外域、调度 | 单轮全域闭合 | 当前域负证据 + 静态起点 + 本轮外域判据 | 原样 |
| `solve:486–534` | 正确标注单域覆盖 | 正确标注独立最后前缀和外域覆盖 | 原样 |

## 5　Base 的具体实现

### 5.1　一次完整分配，保留真正的优化

修改实验副本 `Run.execute` 的推理和循环部分。第 412–423 行保留，包括固定的 `self.a=domain.allocate(p)`、原文导出和请求绑定。随后从有效分配算出容量。不要执行 `domain.bound`、`inference.Analysis.run`、`active_bounds.derive`、`retention.analysis`，也不允许执行后再把结果清零。`active_bounds.derive:82` 会隐式调用保留分析。精确语义中的签名约束仍由 `encoding.bind` 编码，包括 `a["impossible"]` 所对应的原生硬冲突。

用只描述问题定义的中性记录替代推理输出。以下为伪代码，字段名对应真实程序。`proofIds` 中的根只证明分配和模型定义，不含虚构的无解前缀。

```python
C = self.a["effective"] - self.p["n"]
root = digest(data(["rq3-base-v1", self.rid, self.a, C, "nonempty-edge"]))
self.f = dict(C=C, scope=self.a["request"], operators=bool(p["ops"]),
              M=0, D=0, E=1, k=-1, impossible=False,
              retention=dict(enabled=False, reason="rq3-baseline"),
              proofIds=[root])
self.prev = None
self.transfer = None
self.attained = False
self.layout = rectangles.layout(p, self.a, 1, C)
# 创建同结构的 step-1-C 目录，初始化实际计数器，执行 begin_prefix。
# 注册中性 ranks 与 upper 后，才会进入以下查询。
seed = self.decide("FEASIBLE")
best = self.lex(seed) if seed is not None else None
self.exchange("END")
# 检查全域闭合条件，导出本步证据，再交给原有根协议收尾。
```

**禁止复制原第 435 行的 `self.f["k"]=m-1` 到 Base。** 该语句的原前提是 $m$ 为已证静态下界。把 $m$ 改成 $C$ 后若仍这样赋值，`check_sat:264` 会拒绝所有 $M<C$ 的合法见证，`floor:87–88` 还会给出虚高的边成本下界。即使最终某道题碰巧同值，这个副本也必须判为消融无效。

### 5.2　中性目标登记与上界

在实验副本的 `begin_prefix` 完成 `self.program.seal()` 后、首次使用 `self.f["ranks"]` 前完成下列登记。

1. 不做约束推理。用只遍历原始已解析目标声明的只读收集器，按 `active_bounds.derive:53–70` 的**结构遍历**提取优先级，保留隐式默认第 0 层，不运行其中的 `upper/pair_set` 或任何保留分析。对照 `Program.terms` 的来源、种类、优先级和方向。再按优先级降序去重，与 `Program.levels` 逐层检查。不可直接把待检数组赋给期望值再断言两者相等。
2. 对这批原文，默认层只含 `("default",)` 的 `minsome(l+r)`。核对其为唯一第 0 层负项，`implicit/nonempty` 硬约束仍在。令 `f["upper"]` 的第 0 优先级位置为 0，其余均为 `None`，`f["ranks"]` 按第 1 步给出。`active_bounds.optimistic` 在第 0 层减去中性 `floor=1`，得到 $-1$。其他层只使用 `relations.py:119–128` 从真实计分位给出的 `row["hi"]`。不要让中性的空表误变成保留收益为零。
3. 静态文件 `bounds.json` 写入实际分配和明确的中性依据。`target.json` 在目标登记后落盘，保留 `goals.json`。若模型尚未生成就触发容量保护，允许没有模型和目标层文件。证据须明确停止位置。
4. 保持 `self.attained=False`，`retention.enabled=False`。原 `lex` 此时只使用中性上端和未改的精确阈值二分。未进行 `CAPPED/REWARD` 时仍要保留 `maxsome`。`Program.register/eval` 中的目标非空条件、奖励位、方向与优先级仍须完整进入电路。

该设计给 Base 正常的前缀内增量 SAT、位上界和二分证优能力。禁止逐值低效枚举、重复构造同一基础 CNF、改用外部 MaxSAT 或强制 Base 从无效大小开始。

### 5.3　终态与验收

- 仅允许一个物理布局请求，`step=1,m=C,w=n+C`。完成时只有一个基础电路和一个逻辑会话，可有多次 `ASK`。`FEASIBLE` 与 `LEVEL` 是仅有的查询种类，`after, incumbent, layer` 均空。不得有 `EXTEND,DELTA,CAPPED,REWARD,inherit` 或跨步证据。没有新增前缀或剩余域收益判停。
- `FEASIBLE` 无解须有同一会话的完整阴性记录。否则所有层均须锁定、见证核验完成且 `END`、清理成功。终止原因记 `EMPTY` 并另记 `m_eq_C=true`，说明域外为空，不能把该理由误读成当前域无解。
- 内部 `k=-1` 始终代表没有先验已排除区间。实验协议中事先排除区间为空时序列化为 `null`。完整无解可另附本次全域阴性依据。禁止伪造 `[0,C-1]`，也不要用 `[0,-1]` 表示实际证明。根证书应绑定请求、分配、域、会话、否定依据或锁定链及达到向量的真实调用。
- 布局预检或构造失败仍按正常超时、容量、故障流程退出。不能分块、降低 $C$、回退渐进求解或把保护失败记为 UNSAT。

## 6　Base+A 的具体实现

### 6.1　保留 A 的全部静态能力

保留 `Run.execute:424–435` 中的原始 `domain.bound → inference.Analysis.run/conclude → active_bounds.derive → retention.analysis`。保留由事实推导的 $M_0,D_0,E_0$、目标计分说明、初始上界、峰值收益及条件成本分析。仍由 `rectangles.start` 给出 $m_0$，以原生产规则处理有证明的全局矛盾。记 $k_0=m_0-1$。

**单题只做一次静态推理。** 保存只读静态快照，不要每轮重新解析、重复推理，也不要每轮深拷贝大表。原始 `self.f["impossible"]` 的检查要先于读取可能不存在的数值下界。每轮重新创建可写的顶层字典及新的证明 ID 列表。若存在可变的嵌套字段，采用只读共享或写时复制，不能共享会被改动的状态。离线检查静态快照未被修改。

### 6.2　将各前缀变成独立的精确求解

以下伪代码给出 `Run.execute:436–483` 的替代控制流。保留原代码同位置的时间检查、计数、异常传播、文件写入和清理。`step_record` 是供离线核验的历史记录，不能成为下一轮决策输入。

```python
static = freeze_for_reading(derived_facts)   # 不含跨轮传递
m0 = rectangles.start(static)
k0 = m0 - 1
m = m0
while True:
    self.time_check()
    self.f = fresh_overlay(static, k=k0, proofIds=list(static["proofIds"]))
    self.f.pop("transferred", None)
    self.prev = None
    self.transfer = None
    self.attained = False
    best = None
    step = len(self.r["steps"]) + 1
    self.layout = rectangles.layout(p, self.a, step, m)
    # 建立目录与计时，按原 begin_prefix 新建物理程序和会话
    self.begin_prefix()
    seed = self.first("FEASIBLE")
    if seed is None:
        require_complete_current_feasible_negative(self.history[-1], self.sid, m)
        # 只记录本轮阴性，不推进 k，也不追加进下一轮 proofIds
    else:
        best = self.lex(seed)
    self.exchange("END")
    gains = None if best is None else best["values"]["gains"]
    residual = active_bounds.outside(self.f, m, gains)
    # 写当前轮证据，写后释放 program/history/levels 和本轮候选
    if residual["reason"] != "OPEN":
        return best, residual["reason"]
    require(m < static["C"], "nonprogress")
    m += 1
```

`freeze_for_reading` 等是待实现的逻辑。`require_complete_current_feasible_negative` 应当核对当前会话最后一条记录的 `status=UNSAT`、`kind=FEASIBLE`、`m,step` 一致、`after=incumbent=layer=threshold=None` 且 `locks=[]`，并确认否定依据可追溯。本轮确实闭合后，依赖文件写出顺序可按原代码先释放 `program/history/levels`，只保留必要的本轮局部证据。允许沿用任务级 JVM worker、累计计费、原始截止时间、输入与静态事实。每次新 `BEGIN` 必须是新的前缀求解会话。无需为 Base+A 每轮重新启动 JVM。不要将输出历史反向送回求解器。

### 6.3　清除 B 的全部入口

| 原位置与状态 | Base+A 必须满足的条件 | 遗漏后果 |
|---|---|---|
| `execute:436–455` 中的 `best, self.prev` | 新一轮先清空。即使旧域有最优解也必须以本轮 FEASIBLE 为基础 | 变相保留旧见证、分数或 DELTA |
| `first:354` 的 `mu` | 固定为 `max(f["M"],k0+1)`，不含 `prev.m+1`。外域检验另用 `m+1` | 当前前缀内会漏掉旧域中的较小图 |
| `decide:295–300` 与 `query_literals:297–306` | 所有查询 `after=None, incumbent=None`。若有 `layer`，其 `base=FEASIBLE`。普通 LEVEL 无 layer | 改名后的 CAPPED/REWARD 仍可能只搜差集 |
| `execute:459–469` 中的连续空前缀链 | 任意轮允许由同会话、同 $m$、无额外限制的 FEASIBLE 阴性闭合。记录本轮证据，禁止 `f.update(k=m,...)` | 原断言只许首轮 FEASIBLE，会在第二轮误报检查失败 |
| `active_bounds.floor/region/optimistic` | 用静态 $k_0$。每轮 `kBefore=kAfter=k0`，所有计划的 `k` 等于 $k_0$ | 即便只查询 FEASIBLE，也可能暗中强化成本下界 |
| `first:348–367` 的 `transfer, transferred, proofIds` | 本轮新证据只在本轮使用。下轮重置到静态快照 | 饱和收益反证跨轮传递 |
| `first/lex` 的 `attained, locks` | 各轮清空，只用本轮种子、锁定链及价格 | 表面从头求解，实际直接采用上轮最优值 |
| `inherit:405–410` | 绝不调用，`inherited=false`，`inheritNs=0`，`fromCall` 仅指向本轮已核验 SAT | 用旧图替代新一轮证明 |
| `begin_prefix:217–252` 的 `history, high, levels, stats, by` | 保留原有清空与新建。旧 `sessionId` 和 CNF 阈值缓存不得进入下一轮 | 同一谓词的复用混入跨轮效果 |
| `execute:473–480` 写入 `self.prev` | 改写为局部 `step_record`，存至 `steps` 及分步文件。逻辑 `after=null` | 只为记日志保存的对象反过来改变搜索 |

**饱和投影 B07 的归属已预先固定。** 在同一个物理前缀中，若 `first:360–367` 的全部充分条件成立，允许用当轮 CAPPED 阴性证明收益不可达、直接进入下一收益层，并用于本轮外域判停。这属于 A 的当轮提界。必须证明识别出的可投影片段、所有必需端点、封闭出边、投影容量、`hereditary`、`m>=internal`、`full`、`cap>=P` 和本次完整阴性。基础在 Base+A 必须是 FEASIBLE。未知前提一律补问 REWARD。**下一轮不得读取这份传递上界，包括藏在 `f["transferred"]` 及 `proofIds` 中的形式。** 只把 `self.transfer` 清空仍有泄漏。

### 6.4　停止与独立性审计

`active_bounds.outside:110–124` 在 Base+A 保留，使用静态事实、本轮证明与本轮已证优向量。若本轮没有见证而外域仍非空，继续。若前一轮已有解，本轮因资源失败，不能从日志找回旧答案交付。

对每个已闭合前缀，离线验证其模型、查询、锁及外域证据的依赖只落在原文、分配、静态推导和本会话。允许外层计时、步号、累计调用编号及轮次顺序依赖之前的步骤。应能在不读取旧前缀最优值、图或否定结论的情况下检查本轮的推理。串联日志的完整性哈希不构成搜索依据。

## 7　Full 以及如何证明三组只差 A、B

### 7.1　Full 完全照用

`FULL` 必须是 SRC 的生产代码，构建来源、脚本、类、JAR、日志和策略均不改。不给它加计数器，也不重写一个“等价 Full”。从现有文件提取下列行为。

| 运行情况 | 核对的原函数 | 需要看到的证据 |
|---|---|---|
| 静态判空或选首个前缀 | `domain.bound:45`、`inference.Analysis.conclude:424, run:502`、`active_bounds.derive:7`、`rectangles.start:9` | 真实推理根、原域分配、首个 $m_0$ 及 $k_0$ |
| 前一前缀完整无解 | `Run.execute:446,459–469` | `EXTEND` 基础、`after=m_old`、连续阴性链。静态未搜索区间与后续实证空前缀分开记 |
| 前一前缀已证优 | `Run.decide:295–300`、`Program.query_literals:297–306` | `DELTA` 基础、严格的字典序改善、旧域边界和旧增益 |
| 局部收益层 | `retention.py:206–237`、`Run.first:346–375` | `CAPPED/REWARD` 内嵌 `layer.base`，是否有 B07 合法传递、是否真正进入下一轮 |
| 改善或继承 | `Run.lex:377–403, inherit:405–410` | 肯定后完整域层锁，或差集否定后旧图复核及 `fromCall` |
| 安全停止 | `active_bounds.py:87–124`、`Run.execute:470–483` | 内域结论、外域界、剩余区域和停机理由可对应 |

不要要求 Full 每题都触发 B。首轮已闭合、静态判空、尚未扩张就耗尽资源，都没有有效的跨前缀复用机会。

### 7.2　运行前的静态检查

在零求解调用时完成。有任何问题先修实验副本和驱动并重新冻结。

1. 对三个运行树逐文件比对。Full 和冻结 SRC 的运行内容一致，两个副本的白名单仅 `method/release/search.py`。核对构建的 `ReleaseSolver*.class`、入口、`lib/AlloyMax-1.0.3.jar` 及共享 Python 模块。JAR 的 SHA-256 为 `724cd5ed894e8ea2df773654db143fbe13144acd42bda2ed0cf833af72c7ec22`。不重建不同后端。
2. 静态审阅所有可达调用和数据流，至少覆盖 `execute → first/decide → query_literals → check_sat → lex/inherit → outside → solve`。为 `k, prev, best, transferred, transfer, attained, proofIds, after, incumbent, locks, layer.base` 逐个记录写入、读取与允许来源。未调用的旧函数存在于副本不等于功能启用。仅用 grep 查函数名也无法证明禁用。
3. 三组学习器都不能读取清单、任务 ID、别组输出、历史耗时或旧证书。原输入字节中的参考答案字段保持原样，禁止从中提取任何搜索信息。任务号仅在驱动外部按计划选取原文。禁止按家族、原始文件名、题号、散列、输入规模阈值或目标值写特化分支。允许原模型固有的类型、容量、结构与目标规则。
4. 对全部原文做只读签名及目标对账。检查 `m=C`、静态起点和中性上界的推导实现，检查各组脚本语法、导入路径、工具链、只读挂载、可用空间、暂停恢复逻辑和清单。允许在外部 `AST` 上运行静态检查。预检禁止调用 `solve, execute, construct, Worker.launch` 或其他求解入口。
5. 写 `freeze.json`，包含前述版本、证明与补丁散列、各臂实际运行树、环境、协议、计分规则、源码核验程序和 1,869 个槽位。生成只读清单，第一条 `STARTED` 后不允许改变。结果汇总程序与原始回执分开存放。

### 7.3　同批日志的交叉检查

不用额外运行即可发现实现偏差。

- 有相同任务和相同 $m$ 的两份基础模型时，核对分配、宽度、目标注册、输入映射及基础 CNF 的 `baseHash`。若有依赖哈希迭代顺序的变量编号差异，先查原始变量描述、门和目标的对应关系。允许有理由的重编号，不接受未经解释的语义差异。`sessionId` 包含源码构建与命令，不要求跨配置相等。
- Base+A 与 Full 的静态起点、静态事实、第一轮基础语义和首个查询谓词应一致。不要要求 SAT4J 选择完全相同的并列见证或产生相同计时。相同输入及相同 $m$ 的已闭合局部最优向量或空性必须一致。
- 每个配置内部按扩大后的域检查单调性。有已证可行解后，更大前缀不可能被完整证明无解。新前缀的已证增益不能更低。将其他配置已经交付的图投到满足 $M(H)\le m$ 的已闭合前缀检查，也不能出现一个优于已证前缀值或反驳空性的可行图。这是对已有见证的只读复核。
- 模型容量、超时或资源失败不保证有完备的分步日志。缺失字段写 NA，并注明最后完整事件。禁止为检查一致性另跑任一配置。

## 8　严格复用 RQ2 的环境与计时

### 8.1　机器与进程

以 [机器记录](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/248d6cecc382fa2e4feea2257555d41de8ae2c44/rq12/protocol/machine.json)、[启动脚本](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/248d6cecc382fa2e4feea2257555d41de8ae2c44/rq12/reproduce/boot.sh) 和 [测量代码](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/248d6cecc382fa2e4feea2257555d41de8ae2c44/rq12/driver/machine.py) 为准。优先使用 RQ2 的同一物理机、客机镜像、内核、依赖和虚拟机配置。若镜像缺失，先依冻结材料重建并核验，关键设置无法匹配时报告环境阻塞，不用另一台随手可用的机器自行替代。

| 项目 | 固定值或处理方式 |
|---|---|
| 主机与虚拟化 | Intel Core i7-13700F，Windows 11 上的 WSL2/Docker，KVM 与 QEMU 10.2.1，同一时间只启一台来宾，禁用来宾网络 |
| CPU | 宿主侧 `taskset -c 0,2,4,6` 运行 QEMU，`-cpu host -smp 4,sockets=1,cores=4,threads=1`。不得在 4 核来宾中套用宿主编号 |
| 内存 | `-m 8192M`，无 swap，不增加单工具私有 cgroup 内存限制，不提高某一组的 JVM 堆 |
| 来宾 | Ubuntu 24.04.5 LTS，Linux 7.0.0-56-generic x86_64，Python 3.12.3，OpenJDK 21.0.13.1 |
| 频率 | RQ2 来宾名义报告 2111.998 MHz。保留当轮原始记录与宿主动态频率限制说明。3.8 GHz 是早期目标值，不用作本轮强行调频或时间折算依据 |
| Java | 原 `backends.py::Worker.launch:56–62`，`-Xms512m -Xmx3g -Xss16m` 和原类加载日志、classpath、SAT4J。不得覆盖 JVM 参数 |
| 进程 | 每格一个新顶层学习进程、单独临时根及 cgroup v2，只有本格的输入和所选运行树。严格串行，保留 RQ2 系统页缓存策略 |
| 时间 | 每格内外各设同一 180 秒预算。外部墙钟从启动进程前计至进程退出被观测到，内部预算不得跨前缀重置 |

每个来宾启动期保存 boot ID、`/proc/cpuinfo`、`meminfo`、`swaps`、系统版本、内核参数、实际可用核数及工具版本。不同启动期的单调时钟不能直接相减。保持同一客机配置和独占调度，先确保有足够的日志、CNF 和归档空间。

### 8.2　驱动按 R12 副本改造

**所有配置都走 RQ2 的 `tool="M"`。** RQ2 里的 `tool="A"` 会启动原版 ATLAS。这里的 `A_ONLY` 只能是独立字段 `arm`。严禁直接执行原 `rq12/driver/batch.py`，其中硬编码了四种工具及后续 Z3 队列。

| R12 中的原位置 | 实验驱动的必要操作 |
|---|---|
| `rq12/reproduce/boot.sh:5–15`、`reproduce/init:26–58` | 复制隔离启动与资源配置。替换挂载目录、批次包、冻结清单与 RQ3 驱动路径。预检只做静态核对，禁止调用历史探针 |
| `driver/machine.py::layout:31–53` | 从已冻结的 arm 映射取只读树，唯一绑定到隔离根 `/study/M`。保留同样的 `/input/original.trace`、`/out`、`/tmp`、用户和 cgroup。隔离根不挂三组共享历史目录 |
| `machine.py::config:69–73` | 只允许 M 分支的原始命令和环境。不得给进程传 arm、期望值、标签、额外日志选项或求解器策略 |
| `machine.py::measure:119–196` | 保留 `STARTED`、令牌、PID、观察器、看门狗、进程清理、内存事件和 `receipt.json`。只能由外层选择运行树，不得加命中特殊停止 |
| `machine.py::archive:198–208, start:210–213` | 保留完整性清单、压缩比对、子进程回收及来宾资源核验 |
| `driver/batch.py::dispatch:29–67, queue:69–97` | 改成只读 623 条任务和 1,869 个学习槽位。只调用 `learning`，移除 RQ1 入口、原队列计数断言与其他工具分派，防止按 `task_id+tool` 覆盖三份输出 |
| `review/observe.py::independently`、`review/derive.py::origin, receipt, learning` | 在计时区外按 RQ2 的 M 路径复核。仅添加 arm 与源码绑定、两个副本各自的证明协议核对。不得启动 `judgment` |
| `review/recompute.py::cost:52, tables:72–91` | 复用合法交付、Avg180 与配对时间的定义。将对比键换成 `arm`，分母用 RQ3 自己完整的槽位表 |

三个隔离环境中的实际命令完全相同，工作目录为 `/study/M`。

```bash
python3 -B scripts/solve_extensions.py \
  --request /input/original.trace \
  --timeout-ms 180000 \
  --output /out/native
```

进程环境沿用 RQ2 的 `PATH=/usr/bin:/bin`、`HOME=/tmp`、`LC_ALL=C.UTF-8`、`TZ=UTC`、`PYTHONDONTWRITEBYTECODE=1`、`CAPTURE=/out`。不额外设置 `PYTHONHASHSEED` 或 Java 参数，不改进程优先级。不为 Full 单独保留热 JVM。

### 8.3　时间边界与唯一分派

1. 计时前完成目录和只读挂载，持久化唯一的 `STARTED` 和随机 token。`time.monotonic_ns()` 在 `Popen` 前采样 `start_ns`。绝对截止为 `start_ns + 180000000000`。隔离切换、原文读取、构建、CNF、后端、核验、所有前缀、同步导出、程序自身清理和退出都计入。
2. 三组均无公式命中流。`end_ns=exit_ns`，`wall_ns=end_ns-start_ns`。禁止用根结果的 `elapsedNs`、首次见证、某个 SAT 调用或首个输出替代外部时间。外部回收进程树、独立核验、压缩和统计置于计时后。原始 `wall_ns` 不截断。
3. 到时杀整组，保留时间戳和内存事件。按 RQ2 外层规则处理 `wall_ns>180000000000` 或看门狗已触发。内层 `solve:510–512` 的 `>=` 边界保持，内部 TIMEOUT 独立有效。两层都满足才可能成功。
4. 每格保存 `pid.json, receipt.json, stdout, stderr, out/native/, manifest.json` 及证据索引。验证 `cgroup.events` 已 `populated 0`，后代、孤儿均已处理，再允许下一格启动。各启动期计时区间零重叠。不得在等待时并行运行其他学习任务。
5. 续跑只允许尚无 `STARTED` 的下一格。已完成的只校验和读取。若存在启动封条且原始回执完整、令牌匹配，可继续离线处理。启动后无完整回执视为中断，先从既有证据恢复，不能再次启动该格。证据确实无法恢复则披露缺口，不编造终态。
6. 掉电、磁盘不足、依赖丢失、错挂目录等属于实验基础设施事件。用 RQ2 的原有空间检查在格间暂停，恢复后核对同一冻结清单。`623 × 3 × 180` 秒约为 **93 小时 27 分钟**，这是所有格都耗尽预算时的名义学习时长，另需计时外处理。不要设一个更短的整批超时。

## 9　只读核验和反例处置

### 9.1　独立核验每份正式交付

独立核验程序与生产树隔离，避免把 `domain.verify` 再调用一遍当作独立证据。复用 R12 的 [原文解析](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/248d6cecc382fa2e4feea2257555d41de8ae2c44/rq12/concrete/source.py) 和 [具体图检查](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/248d6cecc382fa2e4feea2257555d41de8ae2c44/rq12/concrete/check.py)。核验程序只读取本题原文、本次输出、冻结的规则及审计元数据。禁止再向 SAT、SMT、Alloy 或学习器提交请求。

1. 从 `source.parse(raw)` 取得 `inv`，用 `source.identity(inv)` 固定清单，生成 R12 `origin` 所需的 `inventory,original_sha256,final_scope,mixed_lengths` 等只读字段。`final_scope=inv["n"]+inv["C"]`。保留实际轨迹长度，禁止使用学习器报告的作用域填充独立字段。
2. 对齐 `review/derive.py:79–103,130–163,201–214`。逐项检查启动、实际 arm 对应的运行树和协议、原文、请求封套、退出状态、终态完整性、`end.json` 中三项文件摘要及标准输出最后行。`request.json` 应为 `schema=1, trace="original.trace", B=inv["s"]`。核对 `effectiveScope, domain="COMPLETE@final-scope", uncovered=[]`。
3. 独立读取 `witness.nodes/root/names`，不得只看根公式。调用 `check.assess(parsed, graph)`，依次使用 `topology:10`、`relation_check:49`、`samples:124`、`assess:156`，检查全图结构、别名、逐签名容量、全部约束、非空条件、每条套索与目标。重算 `vector`，对照 `objective,directions,gains`。无附加约束任务同样检查默认非空及边成本。
4. 核对最终值与 `fromCall`、当前或继承的 SAT 图、所有已锁层一致。源图可行与最优性证明链完整是两个字段。未出现根终态、未完成证优或超时时即使有 `queries.jsonl` 的 SAT 图，也只算内部进展。
5. 全域 UNSAT 主张单列。必须具备全域静态矛盾或全域闭合阴性链。交付图计分遵循 RQ2，UNSAT 不计合法图。若同题其他配置给出合法图，立即视为矛盾，禁止静默丢弃。
6. 按题号对齐所有成功向量及方向，任何二者不同都要报告。允许图、语法、并列见证和编号不同。不得把 `expected_hit` 当作成功条件，也不增加参考式命中实验。

### 9.2　只读检查删改机制，不能只比三个输出值

由外部核验程序读取原始 `intent.jsonl,events.jsonl,step-*/queries.jsonl,manifest.json,goals.json,result.json` 和本次 CNF 段。明确列出以下断言的检查结果以及证据位置。

| 断言 | 检查目标 |
|---|---|
| 作用域不变 | 从原文确定 $n,C$ 及签名，再核对每步分配、`w=n+m`、每个 witness 的 $M\le m$ 和目标 |
| 查询确实执行 | 将 PLAN、消息 START、实际 FLUSH、RETURN、核验和本步查询按请求、会话、序号与哈希关联。检查基础和增量段内容、游标及 assumptions。单看查询名字不够 |
| 否定用途合法 | CAPPED、REWARD、DELTA、LEVEL 的阴性不得变成普通 FEASIBLE 的阴性。若用 B07，保留其投影证明。未决调用禁止参与锁层、提界、继承或停止 |
| 单前缀证优 | 从实际种子重建各层 $lo,hi$、每次阈值与锁，核对跳过二分的理由和达到最优值的调用。高位锁必须在后续 LEVEL 中仍成立 |
| Base | 已物化时只有 $m=C$，无静态提界链、无非中性界、无跨步排除、无收益层捷径，根终态覆盖 $R_C$ |
| Base+A | 每个前缀重新完整求解，包括曾经证明为空的旧部分。没有 after、incumbent 或跨步推理父项。允许当轮独立收益证明。静态 $k_0$ 恒定 |
| Full | 新增区域合法，连续空性可追溯，DELTA 正负分支和旧见证复核齐全，全域停止有依据 |
| 截止和清理 | 内外两层时间与事件顺序一致，任务间零重叠，失败没有伪造的最优或无解证书 |

建议离线按 `proof/map.tsv` 重算静态起点、当前价格与外域算术，核对实际判定的作用域、锁值和上界，并验证成功模型的投影及源图。原始响应为 UNSAT 时只确认其来源、对应谓词与后续推论合法。本轮不重新执行否定查询，证据级别保持 `conditional-on-decisions`。若某项只能通过冻结代码和数据流论证，明确标注 `source-audited`。禁止把“没有看见”写作“已证明未使用”。

### 9.3　容量保护是预期应当观察的行为

`rectangles.layout:13–22` 在分配前计算

$$
 w=n+m,\quad
 ports=\lfloor roles\cdot m(n+w-1)/2\rfloor,\quad bytes=8w^2.
$$

`roles` 为允许至少一个算子时的左端口项，加上允许二元算子时的右端口项。保留 `PORT_BITS=1000000`、`MATRIX_BYTES=33554432` 和 `GATE_LIMIT=2000000`，沿用原比较运算。端口与矩阵在布局时检查，电路门限在构造中检查。

以下两题属于原 623 路径，仅用于解释源代码中的容量计算。不得为它们另做调用，也不得用计算结果代替真正派发。

| 已有原题 | $n$ | 原深度 | Base 的 $C$ | $w$ | 预计端口输入 | 预计矩阵字节 |
|---|---:|---:|---:|---:|---:|---:|
| T0516　`robot/RAtrace/final21.trace` | 3 | 11 | 2,047 | 2,050 | 4,200,444 | 33,620,000 |
| T0526　`robot/RRtrace/order.trace` | 3 | 10 | 1,023 | 1,026 | 1,051,644 | 8,421,408 |

第一题静态看来超过两个布局阈值，第二题超过端口阈值。它们能解释为什么**表示容量**和**进入 SAT 后的求解耗时**必须分开报告。仍须由正式进程读取原文，实际记录 `failedStage, diagnostic, events, receipt`，不要预填失败原因。保留 RQ2 归一化标签，并另列 `native_status=CAPACITY` 与 `capacity_reason=PORT | MATRIX | PORT_AND_MATRIX | GATES | OTHER`。单有 Python `MemoryError` 不能证明来宾已耗尽 8 GB，也不能推断理论上无法求解。

### 9.4　失败分流

- **真实资源及工具失败**。外部或内部超时、实际 OOM、容量保护、崩溃、UNKNOWN、未合法交付，均保留真实退出信息与全部原始证据。沿用 RQ2 规则计入分母。禁止因为失败而重跑。
- **协议故障**。程序路径或输入不符、依赖缺失、启动重复、时窗重叠、取证或调用归属不明，单独记 `PROTOCOL_ERROR`。不能按算法失败扣 180 秒蒙混过关。受影响的正式统计依 RQ2 缺失规则记 NA。
- **正确性或消融故障**。真实图不合法、目标错误或冲突、假 UNSAT、上界不安全、Base+A 偷用前缀证明、Full 被修改等，保留最小冲突证据索引。结论标记无效，不能只删除冲突题继续宣布收益。优先在已有材料上定位首个偏离的函数、会话、查询与证明前提，不在本轮改正式算法或重跑计分格。

## 10　记录机制证据，回答“为什么”

不增加学习调用，不改生产计数器。对三组相同字段做离线提取。主表只展示必要指标，完整证据留在 CSV 或 JSONL。

### 10.1　输出的数据表

| 文件 | 一行是什么 | 最低字段 |
|---|---|---|
| `runs.jsonl` | 每次顶层学习 | slot、arm、题号、track、原文散列、构建与协议、启动令牌、时窗、预算、终态、退出码、失败阶段、证书级别、协议核验、图核验、报告向量、重算向量、方向、见证摘要、证据路径 |
| `steps.csv` | 每个实际尝试的前缀 | 会话、step、$n,C,m,w$、尝试/构造/装载/闭合标记、$M_0,D_0,E_0,k_{\rm before},k_{\rm after}$、本轮增益、图的实际 $M,E$、是否继承、传递来源、外域上界与停止理由 |
| `queries.jsonl` | 每个已观察逻辑请求 | 会话、实际序号、`kind`、`layer.base`、`after`、`incumbent`、锁、阈值、`mu`、收益目标、成本限制、假设、`action`、调用号、响应、核验、引用及证据位置 |
| `pairs.csv` | 每个原题 | 三组是否成功、向量、原始时间、惩罚时间、失败类别、主对照的共同状态及比值、关键机制差异。必须有 623 行 |
| `exceptions.csv` | 每个失败或矛盾 | 原始状态、归一化状态、资源证据、最后完整事件、对照侧状态、首个偏离位置、是否影响可报告性 |
| `summary.csv, contrasts.csv, mechanisms.csv` | 组别与对照的聚合 | 见第 10.2 和第 11 节。每列能追到原始计数和实际分母 |

### 10.2　计数器的正确解释

1. `Run.exchange:142–215` 中 `ASK` 的 `FLUSH` 表示已实际发出一次后端判定。`actualCalls, returnedCalls, completedCalls, verifiedCalls` 依次记录发出、返回、完成和核验。每次顶层正常成功要求所有实际发出项均闭合。失败可呈递减关系。`logicalQueries` 含静态消解和同会话重用，不能代替实际调用数。`BEGIN,APPEND,END` 都只记为会话操作。
2. 每轮 `byKind[kind]` 下标 0–4 依次为逻辑数、发出数、返回数、完成数、核验数。对成功任务检查每步及顶层合计。`LOAD_CONFLICT,FALSE,REUSE` 无新增 ASK。只存在 `PLAN` 或 `START` 而无已确认发送痕迹时，报告状态未知，不能补造实际调用。
3. 将 `effective_base = query.layer.base if query.layer else query.kind` 单独保留。`kind=CAPPED` 或 `REWARD` 时，仍可能服务于 EXTEND 或 DELTA。按 `kind` 统计实际调用总数，按 `effective_base` 解释其目的。两列不相加。`reusedProofs` 仅反映同一会话的同谓词复用，不能当作跨前缀继承次数。
4. 每步新装载规模用本步 `baseClauses+addedClauses` 及 `baseVars+addedVars`。最大单会话规模取完整步骤的最大值，累计处理量取各步之和。不要将累计量当作峰值内存，不要把多轮基准构造总数当作最大单模型规模。对部分装载还要区分已生成与已确认装载。
5. `m_attempted_max` 从可确认的布局请求取最大值。`m_loaded_max` 仅看确认装载，`m_closed_max` 仅看完整闭合。布局前失败时，预计宽度与实际物化宽度分列。未到达某阶段的结构指标为 NA。完整记录显示没有真实 ASK 时调用数可以为 0。残缺日志只报可证下界或 NA。
6. 内部阶段用 `inferenceNs,buildNs,cnfNs,loadNs,appendNs,solveNs,transportNs,verifyNs,cleanupNs` 等现有字段。`firstVerifiedNs` 为内部首次核验，不能替代墙钟。`inheritNs` 是核验时间的组成部分。不要重复加入或强求内部计时相加恰等于外部墙钟。

### 10.3　A 的解释链

从同一题的 Base 与 Base+A 读取原始 $C$、Base 是否受布局或门限阻断、Base+A 的起点和最大装载 $m$、最终停止理由。对共同成功同值题，比较最大单会话子句数和累计子句数、构造与 CNF 时间、实际 ASK 和总墙钟。分别回答以下问题。

- Base 失败而 Base+A 成功的题中，有多少是布局预检、构造门限、实际 OOM、超时或其他原因？反向有多少？
- Base+A 有多少在 $m<C$ 时用 `BOUND` 证明外域无改善？有多少到达全域？有多少静态结束？区分有证明的提前停止和因超时中断。
- 单个模型缩小后，是否出现多轮重建造成的累计开销增加？若峰值模型变小而总耗时变长，两项如实并列。
- 对容量保护拒绝的题，只能说渐进物化在**当前实现容量和环境下**让更多请求进入求解或完成。不能把保护前的极短退出时间或 180 秒惩罚换算为 SAT 加速倍数。

### 10.4　B 的解释链

以 Base+A 与 Full 全部配对为主。首先报告各组多少题进入了第二个前缀、多少题首轮已经结束、多少题在首轮结束前失败。对 Full 进一步记录下列事实，不以它们筛选主表。

| 现象 | 判断依据 | 可支持的解释 |
|---|---|---|
| 已证空前缀被利用 | 由完整空前缀证明产生的 `EXTEND`，含层内基础 | 下一轮只探测新增区域 |
| 动态界真正变强 | 同一条实际查询、同一区域下，比较已用 $k$ 与代入静态 $k_0$ 的 `floor` 或 `price` 算术值，其他输入固定 | 区分更新了 $k$ 与实际获得更紧阈值。只做算术，不生成或重求查询 |
| 严格改善 | DELTA 基础的成功种子及后续完整域重优化 | 需要继续优化的扩张有多少 |
| 最优继承 | 完整 DELTA 阴性、旧见证复核和 `inherited=true` 同时出现 | 哪些扩张可以跳过本轮重新证优 |
| 上界传递 | 本步 B07 证据被后继步读取并实际收紧目标上界 | 区分当轮提界、跨轮使用和未生效 |
| 成本变化 | 配对的总 ASK、LEVEL 的实际 ASK、`solveNs` 和墙钟 | 判断复用收益是否抵消差集查询、复核与构造开销 |

补充给出同题共同到达且完整闭合的同一 $m$ 上，两组本轮进行的实际查询类型与数量。记录覆盖步数与不重合步数。只使用已有日志，不为配齐前缀而强迫任一组继续运行。某一轮继承不能自动算作节约了固定次数的查询。若 Base+A 当轮本来也能直接取界，其省下的 LEVEL 可能为零。若只有很少题出现跨步机会，结论就应限于本批使用率及可观察影响。

## 11　固定计分和最终对照表

只设 `plain`、`constrained` 及二者按题合并的 `all` 三个汇总口径。它们来自相同 623 个三元组。无需新增分层、题族挑选、其他样本或任何新性能实验。

### 11.1　成功、Avg180 和配对时间比

沿用 RQ2 的 `review/recompute.py::cost`。正式成功要求 `protocol_ok && delivered && source_valid && report_ok`。M 的正式图来自完整 `OPTIMAL` 终态。另记 `proof_audit` 用于判断整批消融是否可解释。若核验发现协议或正确性矛盾，须先执行第 9.4 节的审计处置，禁止简单改一个成功标记掩盖问题。

令 $S_{i,c}$ 为任务 $i$ 在配置 $c$ 的合法交付指示，$T_{i,c}$ 为真实外部墙钟秒数。对预先固定的每个组 $G$ 计算

$$
 \mathrm{Solved}_{G,c}=\sum_{i\in G}S_{i,c},\qquad
 \mathrm{Avg180}_{G,c}=\frac{\sum_{i\in G:S_{i,c}=1}T_{i,c}
             +180\cdot\sum_{i\in G}(1-S_{i,c})}{|G|}.
$$

失败统一计 180 秒，包括很快返回的容量失败。保留真实原始用时作为诊断。协议损坏不得按资源失败计分。总组由 623 条原始记录重算，不能对两个分组的均值简单取平均。

对两条主对照 $X\to Y$，同时报告

- 新增成功数 $N_{01}$、丢失成功数 $N_{10}$、共同成功数 $N_{11}$ 与共同失败数 $N_{00}$。四者之和等于固定分母。净增为 $N_{01}-N_{10}$。
- 全组交付代价改善为 $\mathrm{Avg180}_X-\mathrm{Avg180}_Y$ 秒，正值表示改善。
- 在双方均合法交付、方向及完整目标相同的题上，先逐题算 $T_X/T_Y$ 再取中位数，时间用原始纳秒，不做预舍入。比值大于 1 表示后者更快。列出实际配对数，空集合填 NA。发现目标冲突必须显式列出并阻断正确性结论，不得仅从中位数的分母删除。
- 对有完整计数的共同成功同值题，给出 $ASK_X-ASK_Y$、$LEVEL_X-LEVEL_Y$ 及建模量变化的配对统计，方向与时间比保持一致。分母和口径须紧邻显示。计数为零时用差值，避免除零。单边失败的部分日志不混入完整工作量节省估计。

成功率、时长和机制结论均以实测为准。Full 这次独立运行与历史 RQ2 在截止边缘可能有差异，禁止把旧成绩设为必须复现的门槛，也不得为追平旧成绩重启请求。

### 11.2　交付报告只需三张主表

**表一　性能与失败构成**　每个范围三行，共九行。

| 范围 | 配置 | N | 合法交付 | Avg180 秒 | TIMEOUT | 容量保护 | OOM | 其他未交付 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 按固定组填 | 按固定配置填 | | | | | | | |

**表二　两项技术的增量收益**　每个范围两行，共六行。

| 范围 | 对照 | 新增 | 丢失 | 净增 | 共同失败 | 共同同值 | Avg180 减少秒 | 时间比中位数 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 按固定组填 | Base → Base+A | | | | | | | |
| 按固定组填 | Base+A → Full | | | | | | | |

**表三　机制证据**　A 栏列出完整物化被阻断后恢复交付的数量、提前闭合数、配对最大及累计子句变化。B 栏列出多前缀机会、发生 EXTEND、DELTA、继承和提界的题数与次数、配对实际 ASK 与 LEVEL 变化。按第 10 节给出各自分母。其余细节放明细表，毋须写论文段落。

结论按“覆盖是否增加、计入失败的代价如何变化、共同完成题的速度如何变化、证据支持什么机制”回答。若这些指标方向不一致应并列报告。一次运行没有重复测量，不能声称普遍或统计显著加速。B 即便零收益、负收益或只在少数题触发，仍是合格实验结果。

## 12　交付、复算和停止条件

### 12.1　最小交付物

所有材料放在新的隔离实验根目录，原生产树、RQ1/RQ2/RQ4 分支、旧结果和论文必须保持原样。优先交付本地可复制的完整材料及便于检查的脱敏轻量包。若项目已有授权要求推送，仅在独立 `results/rq3` 结果分支提交实验工具、补丁、证明、清单和脱敏结果。不能推送到 `main`、覆盖旧分支或公开私有原始日志。

| 目录 | 必交内容 |
|---|---|
| `plan/` | 本指引副本、两份 CSV、输入与源码固定记录、环境快照、时限、计分和冻结散列 |
| `proof/` | P1–P8 的推导、前提、对应源码及证据、状态数据流审查 |
| `variants/` | `BASE.patch`、`A_ONLY.patch`、副本创建脚本、差异白名单与校验结果、未改 Full 的文件清单 |
| `driver/` | 隔离挂载、串行调度、物理配置、时钟、回执、崩溃恢复和存档工具 |
| `audit/` | 独立原图与向量复算、日志证明链、消融开关有效性、计时与完整性核验 |
| `raw/` | 本地原始文件、CNF、启动封条、事件、查询、证书、回执、各格摘要及原始压缩包索引 |
| `review/` | 第 10 节明细表、第 11 节汇总表、异常与阻塞清单、中文实验报告 |
| 根目录 | `REPRODUCING.md`、`acceptance.json`、`SHA256SUMS`、运行记录及归档复算日志 |

至少实现并写明三条分开的命令，分别用于零学习调用的预检、唯一批次分派、只读离线复算。离线命令不得导入学习器、发起求解、写入原始目录或转到批次命令。完整包从原始回执复算，包括已交付图的具体语义检查和机制日志核对。轻量包从脱敏逐题记录复算表格。明确区分两者能独立核对的范围。

### 12.2　最终验收

把以下清单逐项写入 `acceptance.json`，每项附 `expected, observed, status, evidence`。不得用手填的 PASS 替代实际计数。

- [ ] 输入恰好 623 个原始路径，485/138 分组、603/20 目标类型、621 个不同 Git blob、所有原文逐字节核对通过。
- [ ] 证明冻结时间先于副本修改，副本与程序逐函数对应。Full 与 SRC 运行内容一致。两个补丁的实际差异无越界，正式算法和论文改动为零。
- [ ] 三组各 623 次，共 1,869 个唯一学习启动和 1,869 个合法终态回执。plain 为 1,455 次，constrained 为 414 次。每个 `task_id × arm` 恰有一次。重复、缺失、越界调用、额外求解、计时重叠均为零。
- [ ] 每格的实际输入视图、运行树、命令、内外预算、资源和退出状态可核对。环境无法保持一致时明确报告，不得把不一致批次写成完全复用 RQ2。
- [ ] 每份正式 OPTIMAL 图独立复核。没有无效图、错报目标、彼此矛盾的向量或可行性结论。每份无解主张和停止理由都有可追溯依据。超时、容量与后端异常没有最终最优声明。
- [ ] Base 全域、Base+A 逐轮无跨步依赖、Full 原生复用的断言通过。各组的实际 ASK 与已闭合步骤计数对得上，残缺日志和证据局限逐项披露。
- [ ] 623 行三元配对完整。两个对照均给出新增、丢失、平均交付代价、同值配对时间比和机制证据。保留所有不利结果。
- [ ] 完整材料归档后解压，校验散列并只读重算。规范化的逐题表及三张主表逐字节一致。记录未公开材料索引、磁盘路径及完整性摘要。

**最终返回规则**　所有门槛满足时返回 `COMPLETE_SCOPED`，并给出三张表、两项技术分别带来的收益或损失、观察到的局限和复算入口。若全部调用已结束但有不可消解的语义冲突、消融泄漏或协议破坏，返回 `COMPLETED_WITH_ISSUES`，不得宣布有效消融。若真实依赖或不可恢复的中断使批次无法完成，返回 `BLOCKED`，列出最后封条、实际完成数、未执行槽位、证据与恢复条件。不要将“等待正收益”作为继续调参、加实验或改变算法的理由。

**完成后停止。** 不自动开始后续算法优化，不追加比较对象或数据集，不修改论文。
