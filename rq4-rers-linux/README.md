# RQ4 · RERS 正式赛工业组件与 Linux sleep 规约演化

**COMPLETE_SCOPED**　正式派发、盲评及[干净解包复算](verification/clean-replay.txt)均已通过执行验收。 所有 1,126 次计分调用均有独立回执。248 个合格模板，482 个不同训练包，0 个排除，0 个别名，0 次复派。主组 D17 有 589 次调用，R17、D41 和 D83 各 179 次。敏感性分组不并入主表分母。

[中文结果与失败归因](results-zh.md) · [冻结汇总器原始报告](review/report.md) · [逐项结果](review/outcomes.csv) · [复核方法](verification/README.md) · [公开包和私包散列](package.sha256)

## 主结果

每格为双向行为验证通过数 / 该工具在本轨的合格模板数。M 为 MacroATLAS，A 和 S 为作者版 ATLAS、LTLSketcher 加只读输出观察。S 的接口仅支持本研究的补全任务。

|D17 轨道|M|A|S|
|---|---:|---:|---:|
|[RERS 补全](review/R-C.csv)|52 / 89|0 / 89|18 / 89|
|[RERS 修复](review/R-R.csv)|45 / 151|0 / 151|不适用|
|[Linux 新上下文补全](review/L-C.csv)|2 / 4|1 / 4|1 / 4|
|[Linux 历史修改](review/L-R.csv)|1 / 4|1 / 4|不适用|

RERS 修复中 M 通过 22 个 AP 重接和全部 23 个 U 换序，55 个 XCH 全部超时。A 在 RERS 主组有 209 次栈溢出，没有合法交付，无法进行同题成功时的后端速度比较。Linux 四次真实修改来自同一监视器，训练词和反例均在形式布尔域上，未在内核运行时重放。

## 审计入口

- [学习前 Git 承诺](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/257a501f4d2722c2167e3522b583548adc4edafb)锁定[计划](prereg/freeze.jsonl)、[软件与镜像清单摘要](prereg/committed.json)、[版本](protocol/protocol-lock.json)、[来源合同](protocol/source-contract.md)、[验收合同](protocol/verification-contract.md)和[证书路径调整](protocol/pre-dispatch.md)。正式计划 SHA-256 为 `c51e554a11e06807f9aef031075345d06d95bcf1756ba75cd693a6666584e588`。
- [来源资格](review/qualification.csv)、[抽样覆盖](review/coverage.csv)、[配对](review/pairs.csv)、[敏感性](review/sensitivity.csv)、[各类失败](review/failures.csv)、[反例](review/counterexamples.csv)与[Linux 逐例](review/linux-cases.csv)全部保留。原评分中的 8 条 NO_OUTPUT 经原日志复核为 JVM 致命错误。[新旧归因](verification/terminal-causes.csv)均可回查，判分不变。
- 在本目录运行 `python3 -B verification/check.py` 可用标准库重建计分台账、主表与配对。运行 `python3 -B verification/package.py` 核对发布文件和公开包摘要。[原件重建](reproduce/README.md)与[源语义复核](verification/README.md)另有说明。无需复跑学习。
- 用户授权的私有副本保留原生输出、第三方原件、盲评映射和所有证据。公开版本只含复现程序、研究派生数据和脱敏记录。首次解包失败及后续处理见[恢复记录](verification/recovery.md)。
