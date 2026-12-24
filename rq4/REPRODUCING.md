# RQ4 下游实验复核

## 先核对公开包

在 `rq4/` 下，用 Python 3.11 或更高版本执行以下命令。前两项检查文件字节与公开表格，第三项由原配套包的脚本独立计算配对结果。任何缺失、重复或种子不一致的回执都会使计数失败。

```bash
sha256sum -c SHA256SUMS
python3 -B reproduce/verify_public.py
python3 -B protocol/summarize_pairs.py protocol/schedule.csv reports/results.csv
```

[冻结计划](protocol/plan.json)绑定输入包、工具和脚本。[调用顺序](protocol/schedule.csv)以包为单位，每包的字母顺序就是派发顺序。[任务清单](protocol/tasks.csv)覆盖去重后的全部性质及两个任务方向。[原件清点](inventory/inventory.csv)的原始路径相对官方压缩包。[性质表](inventory/properties.csv)中的路径相对解包后的 `rers_19_industrial_ltl_training/`。性质行、AST、官方真值、两个方向的可满足性证据可以按组件及编号在 `inventory/<组件>/properties.json` 查到。套索表的 `original_loop` 和 `alignment_loop` 是事件下标，`words.json` 的 `loop` 是边下标。训练包内同一词的不同使用记录按 `pack_id` 区分。

原件、所有原生日志、私有原始抽样池和逐步求解器证书单独归档。公开目录中的 `private/` 是学习结束后公开的评估数据，包含参考、变异、映射和选用的轨迹，学习虚拟机从未挂载这个目录。公开包可核对计分及重建验证问题。验证原始求解器证书还需要独立归档或重新运行。计划中的 `pool.json`、`preflight_hash` 及原始补丁散列对应独立归档。公开的 [预检摘要](protocol/preflight_summary.json)保留对实际后端调用的检查，已去除原始进程跟踪。公开补丁在比较时忽略上游 CRLF，精确插桩由 [observe.py](reproduce/observe.py) 实现。

## 数据和版本

从 [RERS 工业训练页](https://www.rers-challenge.org/2019/index.php?page=industrialTrainingPhase)取 2019 年 3 月 13 日的 LTL Training，并按[事件和无效输入定义](https://www.rers-challenge.org/2019/index.php?page=problemDescI)解释。压缩包 SHA-256 为 `9cbc1c7559093103c01258d271944a9e38209107cf6105f38c781a3addaa7992`。提取脚本验证哈希、拒绝覆盖和路径逃逸。文件以只读模式保存，程序重放和编译均用独立目录。

| 工具 | 固定源码 | 实际配置 |
|---|---|---|
| M | [MacroATLAS](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/27cdf60784491d18e53f5f5bdd85150abdca1b3d) | 生产入口，SAT4J，原生 3 GiB 堆 |
| A | [ATLAS](https://github.com/cmu-soda/ATLAS/tree/e0cd7f88b309126421103d858617a0042138e39c) | 作者 [Benchmark 命令](https://github.com/cmu-soda/ATLAS/blob/e0cd7f88b309126421103d858617a0042138e39c/README.md#benchmark) 指定 OpenWBOWeighted，子 JVM 原生 4 GiB 堆，首次可满足域 |
| S | [LTLSketcher](https://github.com/rajarshi008/LTLSketcher/tree/17723afb1ae4d32c98a43376187e83350411fbbb) | 默认 tree 和内部 maximumSize 30，仅补全 |

Flie 未参加，S 未参加修复。二者都没有本轮修复需要的完整旧边分层目标，Flie 还缺少原生草图接口。未参赛组合不计失败。A 在库初始化时的固定冷启动与学习查询分开。预检记录了选择器、子 JVM 实参、JAR 打开和原生 WCNF 调用。A 的观察器只读取已返回的实例和查询散列，S 在 Type-0 替换和 reduce 之后导出 AST。观察器的时间包含在正式墙钟里。

## 从头复现实验

使用一个有 `/dev/kvm` 访问权的普通 Linux amd64 账户。工作目录须全新，位于支持 Unix 权限和稀疏大文件的 Linux 文件系统。参考环境为 Ubuntu 26.04、OpenJDK 21、Maven 3.9.9、gcc、git、curl、e2fsprogs、dpkg、Python 3 和 micromamba。需要访问 Maven Central、GitHub、Ubuntu 软件源、conda-forge 和 PyPI。客机核数和内存固定，主机频率、宿主负载和工具版本会影响实测时间。

```bash
# 由当前 rq4 目录开始
D=$(realpath reproduce)
work=$(mktemp -d)
cd "$work"
git clone --no-checkout https://github.com/ChenKaichen-SCUT/MacroATLAS-new.git macro
git clone --no-checkout https://github.com/cmu-soda/ATLAS.git atlas
git clone --no-checkout https://github.com/rajarshi008/LTLSketcher.git sketch
bash "$D/python_env.sh"
bash "$D/prepare.sh" macro atlas sketch
cmp out/protocol/schedule.csv "$D/../protocol/schedule.csv"
cmp out/protocol/tasks.csv "$D/../protocol/tasks.csv"
bash "$D/guest.sh" official
bash "$D/assess.sh"
```

[Ubuntu 包清单](protocol/ubuntu.json)和 [Python 环境](protocol/conda.json)锁定本次使用的包。若旧版本退出镜像，需要从归档源取同一哈希的包。本轮只在实验目录解开系统包。脚本不更改主机内存、交换策略和系统服务。`prepare.sh` 从三个 Git 对象导出干净副本、构建一次、核对数据、运行探针、冻结并检查所有参考见证。脚本不会调用历史数据集。正式调用只在 `guest.sh official` 发生。新的预检有自己的时间和进程号，比较冻结任务时可直接核对上面两个 CSV 和所有输入哈希。工具构建目录树和测量值的哈希无需跨机器相同。

[虚拟机启动器](reproduce/vm.sh)使用 Linux 7.0.0-56、KVM 4 vCPU、8192 MiB、独立 ext4、无交换及无网络。[调度器](reproduce/dispatch.py)只提供匿名文件，每次使用新的 UID、GID 和临时目录。下一个 UID 必须不能读取先前的输出和回执。外部单调时钟从创建进程前开始，覆盖整个进程树和候选落盘。达到 180 秒触发清理，实测墙钟可能略超过 180 秒。所有超时逐项保留，不能作为完成时间。对照 [版本修正记录](protocol/revision.json)，早期隔离检查发现标准输出的权限过宽，第一版全部废弃，正式表只使用修正后的完整一轮。原版学习器、抽样、工具顺序、预算未变。复现只需执行修正后的版本。

## 独立核验

1. [models.py](reproduce/models.py) 为每个参考状态找访问前缀，编译算术版 C 的原始转移函数。包装器只接管输入输出和完整全局状态的保存、恢复。同步搜索逐个检查全部声明输入，拒绝输入终止该次执行。m217 的闭合关系保存完整变量值和后继索引，未列出的输入均被拒绝。无效输入不会产生补边。另用未经包装的 C 入口确认差异，按 Java 原始类名编译并重放显式边和日志。数据结构版参与来源与映射核对，没有另算系统或声称其全部程序状态已遍历。
2. [logic.py](reproduce/logic.py) 解析原始带括号公式。`false R b` 直接化为 `G b`，`true U b` 化为 `F b`，其余 R 采用强 U 对偶，WU 用强 U 与 G 的析取。Spot 对原式和改写式检查一般语言等价。每条参考边拆成输入和输出两个事件点，未见事件在投影中全零，模型每一步完整约束所有可见原子。模型与性质及其否定分别求积，记录判空规模和套索。闭合模型上的双类性质才用于构造任务。
3. [tasks.py](reproduce/tasks.py) 与 [sampling.py](reproduce/sampling.py) 用协议给定 JSON 序列的 SHA-256 排序。先选一个语法位置或一处变异，再确定 AP、训练区和隐藏区。根和首个端口固定，修复训练包含错误与正确旧行为。每个原日志行只有一个确定的闭环扩展，按最短前缀及周期合并重复来源。每性质共享原日志、4,000 条固定随机种子的合法路径，以及参考和故障产品套索的合法变化。原始日志和增加的事件数见各组件的 log_summary。采样上限 256 个事件，只对训练包按最长轨迹等长展开。主种子 17，另外两组各自独立计数。全部参考见证由 [witness.py](reproduce/witness.py) 调用独立源语义检查器重验。
4. [delivery.py](reproduce/delivery.py) 按退出状态、正式结果、全部节点、具名绑定、图的两个作用域、结构、目标和训练样本核验。M 的原生证书按其实际保证等级报告，依赖后端判定的证明仍有该条件。A 的输出只表明在原生停止策略下取得可行候选。S 只按公开草图与统一的 15 个共享非 AP 节点上限检查。独立验证不推导统一的全域最优性。
5. [blind.py](reproduce/blind.py) 接收无工具名的候选、模型与参考，按两方向交集判空。一个候选共用 60 秒，给出反例时用独立的首次重复位置遍历算法逐步重放。隐藏集评估在计时后进行。所有产品详情以匿名编号保存在 `validation/`。FAIL 才表示有具体行为反例。没有学习交付时，等价结果为 NA。
6. [replay.py](reproduce/replay.py) 在临时目录从原始回执重建交付表、指标表和配对表，重验 M 证书及两端完整图，重放模型产品，逐字节比较派生表格。判定时间来自原始盲验。独立复算无需再次学习。

```bash
# 在保留私有运行证据的工作目录中
env/bin/python -B "$D/replay.py"
```


## 额外的公开模型复核与非计分诊断

在已完成上面准备工作的 Linux 目录，以下命令使用公开候选和从原件重新提取的参考图，可独立检查所有交付和回放反例。它无需原始回执或再次调度学习。对原生证书的完整检查仍按前节复算。

```bash
env/bin/python -B "$D/replay_models.py"
```

复核大输入的原版与观察器输出时执行以下命令。它只运行两次独立合成输入，使用 6 个 AP、32 个等长套索、228 个事件以及可满足的固定公式。该诊断不改变任何已测回执。

```bash
env/bin/python -B "$D/diagnostic.py" prepare
bash "$D/guest.sh" diagnostic
env/bin/python -B "$D/diagnostic.py" read
```

## 独立归档

本次私有归档 `RQ4-private-evidence.tar.gz` 的 SHA-256 为 `1a56acdaac1653c57a93069ba37f9a68edef4f8fed1068f5adeaa08adfafdd41`。内含正式及已废弃的原始回执、输出流、M 证书、预检和诊断、模型同步关系、抽样与盲验记录。原始 RERS ZIP 仍按固定散列从官方获取。归档中 `vm/official/runs/<pack_id>-<tool>/receipt.json` 与公开 `delivery/` 记录的 `receipt_sha256` 一一对应。文件内 `files` 表按相对路径绑定每个原始响应和证据。用 `bash "$D/archive.sh" /path/to/new-evidence.tar.gz` 可对一次新的本地实验独立归档。

在干净的重建目录恢复已有证据时，先按准备脚本取得 `M`、`A`、`S`、`AO`、`SO`、`r` 和依赖，在有权限的环境中解包。程序将检查原始依赖文件、工具和观察器的散列。构建产生的原始差异文件含时间戳，由归档恢复。原始证据单独保管，未公开上传。
