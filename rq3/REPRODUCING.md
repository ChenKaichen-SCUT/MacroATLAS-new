# RQ3 复核入口

本轮已关闭。正式顺序与原始条件见 exp/plan 或轻量包 plan。冻结清单 SHA-256 为 9364c401760a899b4d0424da0867a6535dcc3c8d7ba7cba9755a1f0613977399。证明提交 327423aa5552e78e9afc0f01e2d8b5cb7a5b203c，实验程序提交 95c63839798360d50c42cc34373cf66701602253。请用本分支的结果复核，无需启动虚拟机或任何求解器。

## 公开轻量包

在仓库 rq3 目录执行。使用 Python 3.13 标准库。在 Windows 可将 python3 换为 python。输出目录应是新的独立目录。

```bash
sha256sum -c SHA256SUMS
python3 -B verify_plan.py
python3 -B post/tables.py review ../rq3-recomputed
python3 -B post/compare_light.py review ../rq3-recomputed
```

verify_plan.py 无参数仅查计划。提供 --source、--rq12、--traces 可校验三份固定快照。附件原校验记录保存在 plan/kit.sha256，对应原版 README 和指引，公开根校验清单覆盖本次交付。review/runs.jsonl 与 steps.jsonl 是字段白名单导出，保留纳秒、归一化终态、复核结果和机制字段。可复算全部配对、聚合、共同前缀和负面计数，不能从这些字段重建图、判定或私有消息。公开 checks.json 与 recomputation.json 为核验摘要。完整原文、运行树、原始日志、CNF、PID、令牌、运行时镜像仅在本地保留。

## 本地完整包的只读复算

本地保存 RQ3-evidence.tar.zst、同名 .sha256 与交付附件。完整复算不依赖 Git 工作树或网络。Python 3.13.12 与 zstandard 0.25.0。先核对归档摘要，解压到新路径，然后以此路径内的脚本运行。不要将输出写入解压目录。第三行同时检查逐文件 SHA256SUMS、槽位回执、压缩包内容、图、消息和证明前提，并将所有规范化输出与归档 review 逐字节比较。末尾数字为离线核验的并行进程数。它不改变任何学习时序。

```bash
sha256sum -c RQ3-evidence.tar.zst.sha256
python3 -B post/archive.py extract RQ3-evidence.tar.zst restored
python3 -B restored/post/recompute.py recomputed 8
```

也可单独串行核验，依次运行以下命令。最后一行生成脱敏输入并从它重算。post/offline.py 并行版按原顺序逐项调用相同的 check_dispatch、unpack、audit、compare，保持原始核验程序及决定规则不变。post/validate.py 另按原始输出重计边界、配对和调用，不修改原件。每份输入在 exp/inputs，每个槽位在 ledger/raw/R3-NNNN，内有 STARTED、pid.json、receipt.json、index.json、data.tar.zst。包内的 manifest.json 逐文件固定内容，out/native 为原生证据。ledger/session 存各次来宾启动记录。review/archives.csv 映射全部私有压缩包与摘要。stage/batch.tar 是冻结来宾包，exp/frozen.sha256 对应包内字节。G0 与 G2 的供应链记录和三份固定快照分别在 exp/plan、up。

```bash
python3 -B restored/exp/audit/ledger.py restored/ledger serial-check
python3 -B restored/post/tables.py serial-check serial-check
python3 -B restored/post/validate.py restored serial-check serial-check/checks.json
python3 -B restored/post/tables.py serial-check sanitized --sanitize
```

## 当时使用的预检与唯一正式分派命令

以下保留为协议记录。本批已全部结束，不执行第二次分派。原工作目录只读快照来自 SRC、R12 和 DATA 固定提交。acquire.py 是初次导出工具，读取隔离实验目录之外的 Git 对象库。以原版 kit/verify_plan.py 校验 35 项软件对象和 623 份源输入。G0 从 R12 同版构建提取 ledger/native.tar，完成数学证明的提交后，variants/create.py 以该构建独立复制三树，对两棵应用补丁并逐字节核验。exp/driver/static.py 做静态清点。exp/driver/package.py 仅在未出现启动封条前用于封包。冻结后恢复使用原 stage，无需重新生成时间戳或改变哈希。

Windows 11、WSL2 Docker、Ubuntu 26.04 容器、/dev/kvm、无来宾网络。以原实验目录挂载 /work。QEMU 10.2.1 与 Ubuntu 24.04.5 来宾、Linux 7.0.0-56-generic、Python 3.12.3、OpenJDK 21.0.13.1 沿用 R12。镜像在副本中仅增加 /rq3init。宿主 taskset 0,2,4,6，来宾 4 核、8192 MiB、无 swap，名义 2111.998 MHz。主机实际动态频率及争用不受控，时间未折算。scratch.ext4 是临时工作盘，归档不带空闲块和旧临时数据。初始配置为 16 GiB 稀疏文件，ext4 无日志，保留比例 0。预检要求 scratch 余量大于 10 GiB、ledger 大于 8 GiB。原命令在 rq3-host 的 /work 目录执行，两个模式互斥。

零学习调用的来宾预检命令如下。

```bash
bash exp/driver/boot.sh preflight
```

唯一正式分派的历史命令如下。

```bash
bash exp/driver/boot.sh batch
```

batch 自行先做冻结预检。每格只挂本臂的 /study/M 和 /input/original.trace。计时前唯一 STARTED，Popen 前至观察到退出以单调时钟计时，180 秒外层看门狗与内部总限并行，清理后归档并校验。每格使用新进程和 cgroup，所有格串行。恢复时只对无封条的下一格启动，有封条时必须验证令牌和原始回执，缺失则中止，禁止重新学习。原始失败保留，协议异常单列。离线工具不调用 batch 或学习器。没有试跑、预热、额外题或二次判定。

## 解释边界

只认及时、完整、源图和完整向量均通过的 OPTIMAL 交付。外部超时造成的尾部残缺保留最后 FLUSH 和未返回状态，证据不足处为 null 或 NA。已确认发出的 ASK、已返回、已完成、已核验与逻辑请求分别计。LOAD_CONFLICT 为基础装载冲突，不计作新的 ASK。级别为 conditional-on-decisions 时，否定的真实性依赖底层求解器，复算仅核验其来源及用途。没有否定决策的记录单列。静态必需条件与代码隔离等依赖源代码审查。仅允许三组两项既定对照，详见 plan/scoring.json 与中文报告。

## 本次归档的补充说明

本地证据卷的 review 目录完整保存冻结检查器的原始输出。对最后一次 ASK 未收到返回的 271 条记录，原始 queries.jsonl 的 evidence 路径多退了一级。原件保持原样。交付附件用 post/links.py 仅将这些索引解析为各自压缩包的 out/native/intent.jsonl 加原查询哈希，并断言其他键值不变。脱敏包不含消息。查看 review/link-check.json 可核对修订前后摘要。复算器先逐字节核对原始输出，之后可在交付附件目录运行以下命令生成带修正索引的副本。

```bash
python3 -B post/links.py recomputed corrected
```

公开包中的 plan/kit-README.md 是原始说明，其在原附件中的文件名为 README.md。原始根清单和说明在证明与候选提交中保持原字节，最终公开包根目录的 README.md 和 SHA256SUMS 供阅读结果与校验公开材料。冻结清单对应本地 exp 的原始文件。完整复算应使用证据卷自带的 exp 及 post，最终交付附件中的验收与复算摘要单独保存，以免归档校验值自引用。
