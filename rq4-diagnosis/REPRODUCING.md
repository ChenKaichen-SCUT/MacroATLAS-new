# RQ4 集中诊断复核指南

本目录对应一次冻结批次。查看结果从 [总览](README.md)、[逐题表](reports/outcomes.csv) 和 [历史诊断](diagnosis/DIAGNOSIS.md) 开始。正式学习只发生在 G5。无需重新学习即可开展以下复算。

## 版本和信任边界

|对象|固定版本或证据|
|---|---|
|旧实现 M|[27cdf607](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/27cdf60784491d18e53f5f5bdd85150abdca1b3d)|
|只读 E1|[9a289b13](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/9a289b13e647c5c7159837b385749de497373b87/rq4)|
|新 M|[1169722c](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/1169722c107ba96fe3da4db4e71b485c7cc479e7)|
|运行器与计划|[6852efd3](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/6852efd3c95fc67a98f21f623d5b984e6c7297f0)|
|ATLAS|[e0cd7f88](https://github.com/cmu-soda/ATLAS/tree/e0cd7f88b309126421103d858617a0042138e39c)，OpenWBOWeighted，首次可满足域|
|LTLSketcher|[17723afb](https://github.com/rajarshi008/LTLSketcher/tree/17723afb1ae4d32c98a43376187e83350411fbbb)，tree，内置 maximumSize 30|
|原件|[RERS 2019 Industrial LTL Training](https://www.rers-challenge.org/2019/problems/industrial/rers_19_industrial_ltl_training_Mar_13th.zip)，逐文件散列见 [清单](inventory/inventory.csv)|
|环境|[指纹](protocol/fingerprint.json)、[实际客机](protocol/measured_guest.json)、[运行器与镜像](protocol/freeze.json)|

主判据为合法交付且两方向产品均空。无合法交付计 NA，模型预算不足计 UNKNOWN，都不计通过。图以共享非 AP 节点数 15 为统一预算。外部学习限时每调用 180 秒，两个方向共同使用独立的 60 秒判定预算。隐藏集只解释错误。参考见证、历史反例与事后穷举不进入学习。Spot 及后端可信边界、代码级对应和反例见 [证明](../theory/retention/proof.md)、[索引](proof-map.tsv) 和 [同版验收](validation/algorithm/COVERAGE.md)。哈希保证这里记录的内容一致性，不能取代语义验证。

## 公开包只读检查

使用 Linux，保留 LF 和输入二进制字节。启用 Python 断言，读取切勿用优化模式。以本目录为当前目录，先设置 `KIT` 指向用户提供的解压目录。即使没有附件也能执行前四条核验命令。

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE PYTHONPATH JAVA_TOOL_OPTIONS _JAVA_OPTIONS JDK_JAVA_OPTIONS
sha256sum --quiet -c SHA256SUMS
python3 -B reproduce/verify_public.py
python3 -B protocol/summarize_pairs.py protocol/schedule.csv reports/results.csv
python3 -B validation/audit_final.py .
(cd diagnosis && sha256sum --quiet -c ../G2.sha256)
python3 -B "$KIT/verify_schedule.py" . --post
~~~

独立计数脚本从终态、盲验决定和冻结表重新构造分层、全部配对、空分母、等组件权重、剔除敏感性、预算及修复目标。时间比为右侧工具秒数除以左侧工具秒数，仅限共同模型通过。多对取几何平均。单对保留原秒数，空集为 NA。额外的 A 敏感性统计仅作描述。按种子分别汇总，跨种子数量只是调用计数。公开目录沿用 E1 的 `private/` 逻辑路径，内容为已脱敏且在判分后发布的派生参考、AP 映射和词索引，不包含原始日志、数据池文件和运行目录。

## G0–G2 复核

约定 `OLD`、`PRIVATE` 为 E1 工作树与 E1 私包，`O` 为 E1 只读原始运行树。原私包 SHA-256 为 `1a56acdaac1653c57a93069ba37f9a68edef4f8fed1068f5adeaa08adfafdd41`。只使用其正式目录，不计 v1 内废弃批次。所有命令从新的宿主工作区运行。附件校验与回归命令如下。

~~~bash
(cd "$KIT" && sha256sum -c SHA256SUMS)
(cd "$OLD/rq4" && sha256sum -c SHA256SUMS && python3 -B reproduce/verify_public.py)
python3 -B "$KIT/regression/check_rq4.py" "$OLD" > recalc.json
diff -u "$KIT/regression/recalc.json" recalc.json
python3 -B "$KIT/inspect_v1.py" "$OLD/rq4" "$PRIVATE" > old-private.json
python3 -B "$KIT/verify_schedule.py" "$OLD/rq4" --post
python3 -B "$KIT/bound_laws.py" > laws.json
diff -u "$KIT/laws_expected.json" laws.json
~~~

旧证书按旧 M 执行，正式求解器没有兼容开关。旧原始回执重读清单见 [receipt-check.json](diagnosis/receipt-check.json)。[old-products.json](diagnosis/old-products.json) 含 15 个修复最优类别实例和 5 个第 11 号旧补全。通过冻结检查所需的历史数据须另行持有。

[宿主诊断脚本](validation/probes) 与学习器严格分开。在独立临时目录放置 E1 的已构建 M、A、AO、S、SO，原始数据目录链接为 r，Python 环境链接为 env，客机组件为 vm/deps。将该脚本目录内容复制到诊断目录。设置 `O`、`P`、`KIT`、`X` 分别指向旧运行树、新仓库、附件和包含 rq4-work/original 的宿主项目根。相邻的 history 目录放置 G0 复核文件。不得在旧运行树执行写操作。

- `python3 -B m_history.py --sessions` 从旧段重构查询，核对回复投影，并在单独的 Java 工作进程记录统计。拆分运行时从末尾独立会话开始的补充脚本只写尚未完成的会话。`python3 -B mechanism.py` 只使用人工输入对照等价假设。历史时钟与探针时钟不能相加。
- `bash runner/guest.sh diagnostic` 与 `bash launcher/guest.sh adjusted` 仅作受控合成探针。公开版脚本去掉闲置的旧正式入口。`python3 -B front.py` 编译 Front.java 并执行单因素矩阵。另在 A 的同一 JAR 上用 `java -Xms512m -Xmx4g -Xss16m -XX:MaxJavaStackTraceDepth=12000 -cp .:A/bin/Atlas.jar Front front/228-6-32-0 orig` 做非计时前端检查。两个小输入同样以 A、AO 分别复核。有效栈检查依赖原生 attachment 和 VM 参数的对照。详见 [额外对照承诺](diagnosis/stack-extension.md)。
- `python3 -B native.py`、`python3 -B inspect_paths.py` 和 `python3 -B revalidate.py` 分别构造同步记录、复位并追踪区分历史、以新驱动原生遍历闭合主关系。全量关系、路径及前沿保留于新私包。公开的完整主关系按参考状态、程序快照、访问边序列、所有输入的三元判定排列。输入顺序由同变体 metadata.json 给出。三元判定依次为参考边号、程序观察、关系后继。未定义输入要核对显式 REJECT 和空后继。轨迹文件的原始部分与补环延伸错误分开记录。
- `python3 -B evidence.py` 和 `python3 -B finish_history.py` 在原始中间输出上整理诊断。另有 [分歧行](diagnosis/divergences.csv)、[资格及分类](diagnosis/models/decisions.json)、[各变体及语言](diagnosis/models)。硬件和时间有关的原始探针记录不要求跨机器逐字节相同。

## G3–G4 独立验收

以 `M_REPO` 指定本地 Git 仓库且对象齐备。用新临时目录，设置 `PY` 为固定环境中的 Python，`BUNDLE` 指向本公开包。手工反查见 [A](validation/algorithm/A.md)。冻结前没有生成 held 样例。以下展示干净复验顺序，首次 B 仅需要编译 ReleaseSolver.java。

~~~bash
export REV=1169722c107ba96fe3da4db4e71b485c7cc479e7
mkdir learner
git -C "$M_REPO" archive "$REV" | tar -xf - -C learner
cd learner
"$PY" -B "$BUNDLE/validation/algorithm/review.py"
sh scripts/build.sh
"$PY" -B tests/closure/check_retention.py ../micro
"$PY" -B tests/closure/check_retention.py ../held "$REV"
"$PY" -B tests/closure/retention_controls.py ../micro
~~~

## G5 复跑接口

下列代码块是新研究批次的完整复现入口。核查本批请跳过全部学习命令。准备 Git 对象、原件、Java 21、Maven 3.9.9、WSL Linux 环境、本地 KVM 访问权和 QEMU 依赖。使用 `ORIGINAL` 绑定只读 E1 原始树，必须包含 out 与 batch。可用 `RERS_ZIP`、`ENV_CACHE` 和 `DEB_CACHE` 指定本地原件、同版环境及已锁定的 deb 文件。按原件和包散列校验，重新构建全部程序和客机。未使用旧客机或旧求解结果。无环境缓存时使用 micromamba，按 protocol 下的锁文件创建。预检与正式组分开。

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE PYTHONPATH JAVA_TOOL_OPTIONS _JAVA_OPTIONS JDK_JAVA_OPTIONS
export DRIVER="$BUNDLE/reproduce"
mkdir "$NEW"
cd "$NEW"
bash "$DRIVER/python_env.sh"
bash "$DRIVER/prepare.sh" "$M_REPO" "$A_REPO" "$S_REPO"
python3 -B "$KIT/verify_schedule.py" out > schedule-before.json
env/bin/python -B -c 'import json; print(json.load(open("out/protocol/plan.json"))["calls"])'
bash "$DRIVER/guest.sh" official
bash "$DRIVER/assess.sh"
python3 -B "$KIT/verify_schedule.py" out --post > schedule-after.json
~~~

prepare.sh 从协议指定的 Git 对象导出，逐文件验 Git blob，核对构建后实物和客机实际文件。计划含导入包全部私有文件散列、匿名输入和调用键，还绑定驱动、原生关系、观察补丁与预检。派发前复查客机镜像 SHA-256，排他创建 vm/claimed.json。学习客机只接收匿名输入、只读运行时和学习器，文件由独立 UID/GID 隔离。每次记录开始标记和终态。中断时保留磁盘、串口输出和所有已落盘文件。禁止重启已开始的键或用旧回执回填。驱动对已经领取的批次拒绝再次启动。判分在隔离客机中以匿名标识完成。

## G6 只读复算与归档

私包包含真实终态、批次日志、原始证书和诊断材料。它不随 Git 分发，也不包含完整虚拟磁盘和所有外部依赖。受权复核者在原冻结运行树中可执行下列只读复算。若从私包恢复，可在独立目录展开归档，将 evidence/frozen 中的 M、A、AO、S、SO 和观察器 diff 恢复到运行目录根，按 protocol/export.json 验明字节，配置相同版本环境和原件链接 r。replay.py 会重建派生表并复核 replay.json，建议先复制到独立工作目录。

~~~bash
env/bin/python -B "$DRIVER/seal.py" verify official
env/bin/python -B "$DRIVER/replay.py"
env/bin/python -B "$DRIVER/replay_models.py" out
python3 -B "$KIT/verify_schedule.py" out --post
bash "$DRIVER/archive.sh" "$UNUSED_PRIVATE_PATH"
~~~

公开模型复验只需取得原件、同版 Spot 环境与公开包。将 `r` 链接到原件解压后的 rers_19_industrial_ltl_training，在该工作目录中运行 `"$PY" -B "$DRIVER/replay_models.py" "$BUNDLE"`。该检查逐包重取对应组件、性质和映射，核对图、训练、隐藏集和双向产品，并逐一验证反例的环和真值。未决判定不得用离线求出的结果修改。公开封包由 publish.py 在不存在的目录创建，增加验收材料后用其 --seal 重算清单。任何新增报告均应与冻结前计划分开。

### 从原始回执重构发送记录

下列附加复核在本轮私包的全新解压目录中执行。先配置相同的 env 和 r，BUNDLE 为公开工作树中 rq4-diagnosis 的绝对路径。解压目录中已有观察器 diff。与上文的只读复算共用同一次恢复。

~~~bash
cp -a evidence/frozen/{A,AO,M,S,SO} .
export DRIVER="$BUNDLE/reproduce"
env/bin/python -B "$DRIVER/seal.py" verify official
env/bin/python -B "$DRIVER/replay.py"
cmp out/reports/replay.json "$BUNDLE/reports/replay.json"
env/bin/python -B "$DRIVER/replay_models.py" out
env/bin/python -B "$BUNDLE/validation/dispatch/open_regions.py" > recovered-questions.json
cmp recovered-questions.json "$BUNDLE/validation/dispatch/open_regions.json"
env/bin/python -B "$BUNDLE/validation/dispatch/summarize_dispatch.py" crosscheck
for f in crosscheck/*; do cmp "$f" "$BUNDLE/validation/dispatch/${f##*/}"; done
python3 -B "$KIT/verify_schedule.py" out --post | diff -u "$BUNDLE/protocol/schedule-after.json" -
~~~

发送按带时间的 FLUSH 计数，答复按 RETURN 计数。超时末问仅核对下发字节和搜索区域，没有补作求解决定。B07 的适用与实际排除分列。B08 的发送与回答分列。A 的正式阶段仅记录观测到的任务行、查询行、栈异常和图导出。

### 重读历史回执和产品

只使用旧版 E1 检查器。另建一个空目录作为当前目录。OLD、O、BUNDLE 均为绝对路径。先按照 G0 的步骤独立生成 recalc.json。

~~~bash
for dir in batch vm M r out; do ln -s "$O/$dir" .; done
export OLD
export PYTHONPATH="$OLD/rq4/reproduce"
"$O/env/bin/python" -B "$BUNDLE/validation/probes/history_receipts.py"
cmp receipt-check.json "$BUNDLE/diagnosis/receipt-check.json"
"$O/env/bin/python" -B "$BUNDLE/validation/probes/old_products.py"
cmp old-products.json "$BUNDLE/diagnosis/old-products.json"
unset PYTHONPATH
~~~

### 交付边界

[验收清单](acceptance.json) 列示各门槛、证据路径、归档字节数和归档复算状态。[命令记录](validation/commands.json) 按阶段列出以变量替换宿主路径的命令、外层退出状态与各次客机实际参数、时钟和退出码。异常和超时以回执为准。诊断、预检与正式调用分组。该记录不含与实验无关的交互式文件浏览操作。

公开归档包括本目录、仓库的 spec/retention、theory/retention 和 proof-map.tsv。以独立空目录为输出位置，从干净的结果提交执行下列命令可重建相同字节。包内清单核对内容，最终归档的散列置于同名 .sha256 文件，避免归档引用自身的散列。

~~~bash
python3 -B "$BUNDLE/validation/pack_public.py" RQ4-diagnosis-public.tar
sha256sum RQ4-diagnosis-public.tar > RQ4-diagnosis-public.tar.sha256
~~~
