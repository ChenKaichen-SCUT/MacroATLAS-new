# 独立复核入口

本目录和同层 experiment 为外围实现。不要从该分支启动第二轮计分。正式清单与同名散列用于外部复核。学习一律在内部客机重新读取原始 trace，先封存所有原生回执再解码，盲号在首轮解码后由系统随机生成。对公开复核和私有复核分别说明如下。

## 从版本库重新制作输入

在 Linux x86-64 新目录准备用户提供的只读 kit/，解包后直接含 README、SHA256SUMS、主指引、anchors、survey 与 tests。另设 PUBLIC 为本结果分支 rq4-rers-linux 的绝对路径。依据 protocol/protocol-lock.json 的 read_only 准备本地 Git 对象库。M_REPO 同时含固定算法与上一轮 results/rq4-diagnosis 的固定对象，A_REPO 和 S_REPO 各含对应固定提交。U 下分别在 smv、dot、linux 和 navigation 放置来源对象库，前两者取协议给定仓库，后两者均取 Linux 仓库。linux 需含 anchors/linux.json 指定提交及第一父，navigation 只需 survey/refs.json 的 ln.commit。各原件从 git 对象读取，无需工作树。

宿主使用 protocol/host.txt 的环境、Maven 3.9.9、JDK 21、micromamba、git、bubblewrap、e2fsprogs、bash、Python 3、taskset 和 KVM。Ubuntu 包以 protocol/ubuntu.json 和锁定的 dependencies.py 为准。可用 ENV_CACHE、DEB_CACHE 指向完全一致的构建依赖缓存。Python 禁用优化，哈希种子为 0。运行 `bash "$PUBLIC/reproduce/rebuild.sh"`。该脚本仅重建并核对输入，试运行限人工题。与本次不同的系统构建时间、路径、随机盲号、容器元数据和耗时不宜用作规范语义比较。以 inventory/readback.json 的规范输入散列、锚点、全部计划及单项资格为准。

## 本次执行及私有复验

```bash
export KIT="$PWD/kit" EXP="$PWD"
for stage in inventory sources tasks samples preflight freeze; do
  python3 -B experiment/study.py "$stage" --kit "$KIT" --work "$EXP"
done
python3 -B experiment/study.py dispatch --kit "$KIT" --work "$EXP" --frozen "$HASH_RECORDED_BEFORE_DISPATCH" --dry-run
```

将 prereg 中 committed.json、freeze.jsonl 和 tree.json 另存到独立保管位置 VAULT/commitment。完整 tree.json 含环境路径，仅在私包分发。签入 Git 的承诺另存完整树摘要。核对已公布的计划散列后，唯一一次使用 `bash reproduce/chain.sh "$VAULT" "$HASH_RECORDED_BEFORE_DISPATCH"`。该脚本在无中断时依次调用以下四个入口。此处为执行记录，不能追加调用。

```bash
python3 -B experiment/study.py dispatch --kit "$KIT" --work "$EXP" --frozen "$HASH_RECORDED_BEFORE_DISPATCH"
python3 -B experiment/study.py blind --kit "$KIT" --work "$EXP"
python3 -B experiment/study.py summarize --kit "$KIT" --work "$EXP"
python3 -B experiment/study.py replay --kit "$KIT" --work "$EXP" --offline
```

中断时先保留所有卷和宿主串口记录。只能在完全相同环境和散列下对原调用加 `--resume-pending`。客机依已刷盘的 started 标记跳过每个已启动槽位，宿主逐个核对串口顺序。已启动且终态缺失时须披露中断及上下界，完整核对会拒绝签收。学习结束后任何故障只处理原始输出。

私包与同名 .sha256 放在同一目录，执行 `bash reproduce/restore.sh /absolute/path/RQ4-RERS-Linux-private.tar.gz /new/empty-location`。目标需尚不存在。此步骤无需联网或调用学习器。将再次比较运行二进制、原生请求与记录、计时、证书、结构与目标、训练分类、双向产品和见证、四主表与全部侧表。私包不含整台虚拟机。每个槽位从 review/results.jsonl 追到 blind/evidence、blind/candidates、raw/batch-*/runs 与冻结输入，映射独立保存在 blind/mapping.json。公开汇总只使用 outcomes.csv 等去敏材料。
