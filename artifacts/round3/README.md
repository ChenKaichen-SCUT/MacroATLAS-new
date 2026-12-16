# MacroATLAS 第三轮交付

[实现提交 40229f5](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/40229f5dca64a65f87b1a854df8d902d6b4d54f2) · [七项任务与 R0–R7](../../VALIDATION-ROUND3.md) · [验收 JSON](../../acceptance-round3.json) · [复现](../../REPRODUCING.md) · [逐页证明映射](../../proof-map.md)

| 文件 | 内容 |
|---|---|
| [源码包](MacroATLAS-round3-source.zip) | 实现、构建、测试、输入、文档、英文合稿与补充。旧的 artifacts 目录及两份历史验收 JSON 保留在 Git，未重复嵌入源码包 |
| [变更包](MacroATLAS-round3-changes.zip) | 从 a7836ff 起的完整二进制补丁、90 个变更文件、文件摘要及差异统计 |
| [证据包](MacroATLAS-round3-evidence.zip) | 基线失败、三套只读验收包、同版新运行、模型、证书、重放、故障、独立真值、清洁构建与论文编译记录 |
| [外层校验](SHA256SUMS) · [清单](MANIFEST.json) | 字节数、SHA-256 和路径元数据处理记录。每包内另有逐文件 SHA256SUMS |
| [解压复验脚本](verify-archives.sh) · [实测日志](archive-check.txt) | 在空目录实际解压并复查外部结果、负测、模型和摘要 |
| [英文合稿](../../paper-round3/main.pdf) · [独立补充](../../theory/extensions.pdf) | 对应源文件见 [paper-round3](../../paper-round3/) 和 [theory](../../theory/) |

## 使用

在新的 Linux 或 WSL2 Git 检出中使用 JDK 21、Python 及 z3-solver 4.14.1.0 运行校验。脚本默认创建临时目录，也可传入空目录。

```bash
bash artifacts/round3/verify-archives.sh
```

从旧提交应用变更时请用独立的干净基线。对解压出的 round3-changes/MacroATLAS-round3.patch 执行 git apply --check 和 git apply。完整联合运行还依赖 Git 中冻结的旧交付物，建议直接检出新提交。不要把补丁应用到已经包含本轮实现的目录。

解压后优先阅读 joint-02/joint.json、source-checks.json 和 rejected.json。joint-01 是首次联合入口计数失败记录。baseline/before-* 与 baseline/GP-graphs 是真实旧错。baseline/archive 只保存旧版参考所需的包与 241 个旧结果。final/proof 对应最终补丁的干净构建。日志和命令中的本机路径已做可移植化处理。输入、参考、模型、求解结论和证书保持原字节。最终验收报告与解压复验日志独立保存在 Git，避免归档引用自身。
