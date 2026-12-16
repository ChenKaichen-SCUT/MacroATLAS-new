# MacroATLAS 第二轮交付

[实现提交 f92066c](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/f92066c167945cbee7062be0d191cccfe50d9a78) · [验收报告](../../VALIDATION-ROUND2.md) · [机器可读结果](../../acceptance-round2.json) · [理论证明](../../theory/extensions.pdf) · [论文合稿](../../paper-round2/main.pdf)

执行验收的实现基于 [8623b6e](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/8623b6e08e282ad3b1015869ca448da58dd4abcd)。下表中的源码和变更包对应实现提交，发布归档及下载链接单独提交。所有归档内的文件数均包含内部 SHA256SUMS。

| 下载 | 文件数 | 内容 |
|---|---:|---|
| [完整源码](MacroATLAS-round2-source.zip) | 2,603 | 基线应用补丁后的完整源码、依赖、测试、论文及独立证明 |
| [代码变更包](MacroATLAS-round2-changes.zip) | 67 | 62 个变更文件、二进制补丁、应用和校验记录 |
| [验证证据](MacroATLAS-round2-evidence.zip) | 25,967 | 两套外部验收包、命令、日志、真实求解模型、证书、差分对照及机制研究 |

## 复验

在装有 JDK 21、Python 3.10+、z3-solver 4.14.1.0 的 Linux 或 WSL2 环境中，从仓库根目录运行下列命令。

```sh
bash artifacts/round2/verify-archives.sh
```

脚本在新的临时目录中解压归档、核对哈希、复核原始 241 次和第二轮 327 次求解结果，并重放 2,189 个真实后端判定。详细输出见[公开归档复验日志](archive-check.txt)。重新求解全部请求的步骤见[复现文档](../../REPRODUCING.md)。

## 归档与隐私

本地验收先于 GitHub 发布，归档内的工作树记录、报告和时间均保留该次验收的上下文。公开版仅将日志、命令及运行环境记录中的本机账户名替换为 `REDACTED`，并重算相应校验值。外部包、输入、求解模型、结果和证书保持原始字节。[清单](MANIFEST.json)同时列出本地和公开证据包的 SHA-256。下载文件可用 [SHA256SUMS](SHA256SUMS) 核对。
