# A、B、C 扩展验收材料

[验收报告](../../VALIDATION-EXTENSIONS.md) · [机器摘要](../../acceptance-summary.json) · [理论补充](../../theory/extensions.pdf) · [完整论文预览](../../paper-extensions-draft/main.pdf)

实现快照为 [d394f96](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/d394f9670f5c1b9954943740b321d53e688d2010)。验收时的基准为 31dbf65。构建前后的 173 个文件哈希都与实现快照一致。

| 文件 | 内容 |
| --- | --- |
| [MacroATLAS-ABC-changes.zip](MacroATLAS-ABC-changes.zip) | 验收时的 70 个新增或修改文件。保留当时工作树的原始记录和相对路径 |
| [MacroATLAS-ABC-evidence.zip](MacroATLAS-ABC-evidence.zip) | 8,437 个归档文件，包含外部验收包、请求、完整求解模型、见证、查询、日志和论文预览 |
| [SHA256SUMS](SHA256SUMS) | 两个仓库归档的 SHA-256 |
| [joint-01](joint-01/) | 可直接浏览的日志、命令、各任务的宏求解摘要与 C15 逐级查询 |

公开版证据包将命令、日志和测试环境中的本机用户名替换为 REDACTED。原始请求、验收包、模型、求解结果和证明数据保持原样。归档中的 Git 状态记录的是验收时刻。仓库根目录的报告使用可在 GitHub 打开的路径。

## 在新目录复核归档

在仓库根目录使用装有 z3-solver 4.14.1.0 的 Python 3.10 或更高版本运行。

```sh
set -eu
(cd artifacts/abc && sha256sum -c SHA256SUMS)
OUT="$(mktemp -d)"
python3 -B -m zipfile -e artifacts/abc/MacroATLAS-ABC-evidence.zip "$OUT"
KIT="$OUT/extension-evidence/kit"
RUN="$OUT/extension-evidence/joint-01"
(cd "$KIT" && sha256sum -c SHA256SUMS)
python3 -B "$KIT/checks/accept.py" verify --out "$RUN/blackbox"
python3 -B artifacts/abc/inspect_proofs.py "$RUN" > "$OUT/audit.json"
diff -u "$RUN/proofs.log" "$OUT/audit.json"
```

复核读取同批 241 次调用的结果和 643 轮求解证据。随仓库提供的检查脚本从解压目录定位请求，避免依赖原测试机器的绝对路径。要重新求解，请使用上面的 KIT 目录，按[完整复现说明](../../REPRODUCING.md)另选全新输出目录。
