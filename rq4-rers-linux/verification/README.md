# 复核说明

本目录为封存后的审计材料，未改动冻结的 experiment、reproduce、protocol 和 prereg。所有复核命令均从 rq4-rers-linux 目录执行，使用 Python 3.12 或更新版本，保留断言。

## 公开证据

```bash
python3 -B verification/package.py
python3 -B verification/check.py
```

第一条检查逐文件散列并在内存重建确定性 ZIP。加 `--output /new/existing-directory` 可写到已有空目录。目录根的 package.sha256 在归档外，避免自引用。第二条使用原始串口中的启动、终态和回执摘要，核对计划、实际时间、输入、终态、证书级别与两个方向的裁定，按行重建 results.jsonl，核查反例索引、四主表、分层、等权统计、共同通过时间比和全部配对。仅用标准库。公开哈希不能替代原生证书或全日志。

- [批次串口](batch.serial)为密封镜像启动、环境与回执摘要的独立记录。[入口记录](commands.jsonl)保存实际参数、纳秒时间及退出状态。正式派发只有一次，前一条 dispatch 带 --dry-run。
- [结构化证据](records.jsonl)逐调用导出匿名图或 AST、资源、状态、日志指纹、证书等级、方向时限与产品规模。每一行含原始证据索引。私有副本可用 `python3 -B verification/export.py "$RESTORED" /new/records.jsonl` 在不存在的目标文件重建相同字节。
- [归因核对](terminal-causes.csv)保留冻结分类和逐项复核分类。原来的 8 个 NO_OUTPUT 均为 A 调用，其标准输出有 JVM 致命错误和 G1 标记栈溢出的明确签名。冻结判分器未单独匹配这条信息。复核对全部调用检查相同签名，外层超时优先。按第一个可确证原因记这 8 个为 ERROR。相应分组为 D17、R17、D41、D83 的 L-C，每组各 2 个。修改仅限原因标签，未增加交付、通过项或运行次数。旧新原因都能按 slot 和原生日志散列回查。
- [差异路径](witness-paths.csv)在解盲后分析每个已复核见证。以零基时间记录相同算子下子式的真值分歧，优先取轨道上最先能区分的位置。U 使用强直至递推，其他布尔分叉在有多种解释时取首个不同的子式。路径保留 L/R 方向。该分析不参与学习、取样或裁定。

## 源数据与行为复核

依[构建说明](../reproduce/README.md)在独立环境准备原件和只读指引，用 rebuild.sh 生成输入，无需正式派发。下列 EXP 为已生成输入的绝对目录，也可使用私有解包目录。只需该目录中的来源、任务、输入、配套脚本与独立验证依赖。公开脚本不读取其 raw、blind 或 review 目录。

```bash
"$EXP/env/bin/python" -B verification/source_check.py "$EXP"
"$EXP/env/bin/python" -B verification/witness_paths.py "$EXP"
```

第一条复核每个任务包的规范字节、输入身份、所有合法交付的约束、目标与训练分类，重建匿名盲评请求和两方向结果的完整散列，重新检查域产品与所有见证。第二条重新生成差异路径并逐字节核对。重新求值的时间不覆盖冻结的计分时间。RERS 依赖 DOT、SMV 及 Spot，Linux 检查全部原始布尔信号。保留 Spot 依赖的判空限制。

## 原始证据

授权私有归档随同名 .sha256 保存在本地。使用未占用的 Linux 目标路径并预留足够空间。建议至少 65 GiB 可用空间。先对比归档与仓库 [package.sha256](../package.sha256) 对应行，再执行以下命令。

```bash
bash reproduce/restore.sh "$PRIVATE/RQ4-RERS-Linux-private.tar.gz" "$NEW_ROOT"
```

该入口校验内容清单、执行冻结的离线复算，不启动 QEMU、M、A 或 S 的学习入口。外部 M 证书核验使用独立进程，要求宿主允许 bubblewrap 创建命名空间。首次复算保留在 [first-replay.txt](first-replay.txt)，单独解包复验的[完整输出](clean-replay.txt)及执行说明见 [recovery.md](recovery.md)。
