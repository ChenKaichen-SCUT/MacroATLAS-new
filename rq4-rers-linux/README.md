# RQ4 · RERS 正式赛组件与 Linux sleep 规约演化

本提交是正式学习开始前的承诺。此前只有来源调研、独立验证、输入解析、非计分人工题和空派发检查。当前无计分成绩。

|审计项|数量|
|---|---:|
|RERS 性质框|600|
|正式 RERS 组件性质对|89|
|RERS 补全 / 损坏图|89 / 151|
|Linux 新版上下文补全 / 历史修改|4 / 4|
|模板 / 不同训练包|248 / 482|
|D17 / R17 / D41 / D83|589 / 179 / 179 / 179|
|M / A / S 实体调用计划|482 / 482 / 162|
|排除 / 重复包别名|0 / 0|

[冻结计划](prereg/freeze.jsonl) 的 SHA-256 为 `c51e554a11e06807f9aef031075345d06d95bcf1756ba75cd693a6666584e588`。[承诺](prereg/committed.json) 还包括 44,891 个文件或链接的私有清单摘要、客机镜像摘要与运行构建摘要。完整清单包含环境明细，独立保管。原始数据、隐藏映射、虚拟机与运行树不进公共仓库。

- [来源与抽样合同](protocol/source-contract.md) 和 [验收合同](protocol/verification-contract.md) 在数据制作前锁定。
- [派发前实施说明](protocol/pre-dispatch.md) 记录 M 外部证书文件名调整、A/S 观察验证、资源与限制。
- [固定对象及附件散列](protocol/protocol-lock.json)、[输入反读](inventory/readback.json)、[验收微检](protocol/preflight.json) 和 [派发空检](prereg/dry-run.log) 可分别核对。
- [复核入口](reproduce/README.md) 包括从 Git 原件制作输入、私有证据离线复算与故障恢复条件。
