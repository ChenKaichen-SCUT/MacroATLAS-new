# 623 题单次摸底的公开复算说明

本次计时已经结束。公开包仅用于核查本轮结果、复算统计和生成中文报告。它不包含新的学习入口。原始任务由 [ATLAS 固定提交](https://github.com/cmu-soda/ATLAS/tree/e0cd7f88b309126421103d858617a0042138e39c/benchmark) 提供，MacroATLAS 版本为 [27cdf60](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/27cdf60784491d18e53f5f5bdd85150abdca1b3d)。meta/kit/tasks.csv 按路径登记原始输入散列，meta/kit/order.csv 为固定派发顺序。

## 使用方法

在 Linux 或 WSL 中将 MacroATLAS-623-public.zip 解压到一个新目录，进入解压根目录，使用 Python 3.11 以上版本和常见的 GNU 命令执行以下步骤。实测环境是 Python 3.14.4。

~~~bash
sha256sum --quiet -c SHA256SUMS
bash driver/recompute.sh "$(mktemp -d)/recomputed"
~~~

recompute.sh 将 1,246 条 runs.jsonl 和独立核验记录逐项核对，从头生成 pairs.csv 与 reports/ 下的汇总，另用 crosscheck.py 检查顺序、方向、单位、分母、有效性、交付计分及重复组。最后用 cmp 和 diff 核对运行记录、配对结果及报告是否逐字节相同。计算过程不访问历史成绩、仓库、原始学习输入或求解器。

## 证据范围

- checks/index.csv 连接外部序号、任务、进程身份、时段、退出状态和原回执摘要。checks/四位编号/audit.json 保存每次源语义核验，包含实际取得的图、向量及检查反馈。516 个 M 正式声明另有 certificate.json 与验证器原始返回。checks/input-frames.csv 和 checks/timeout-frontiers.csv 保留阶段和时间边界。
- 表内 Ns 后缀表示纳秒。V 为 30 秒内按期交付且通过独立图检查。E 限定为双方均交付且完整目标相同。时间比取 A 的总墙钟除以 M 的总墙钟。P2_V 以秒为单位，未交付按 60 秒计分。NA 表示无法确认或不适用。
- 原始记录中主目录统一替换为 $HOME，主机启动标识替换为 REDACTED-BOOT。保留全部测量值和原始摘要。公开包的 CSV 与中文报告和本地交付件逐字节相同。原始路径中 raw/ 指向单独保管的原始归档，receiptSHA256 和 RAW_SHA256SUMS 对应该归档而非脱敏副本。
- 依照本轮公开边界，未上传带原始机器路径和大体积日志的 MacroATLAS-623-raw.zip。其大小为 965,315,052 字节，SHA-256 为 3e78057931ed0729b5081ad8e825b1053c1192c9b306cd50167b2da6ac6cb25e。解压后有 24,998 个文件，共 3,851,396,075 字节。公开包可复算交付结果和统计，完整证明链的独立重放仍需要原始 CNF、事件及两个固定版本的相关材料。
