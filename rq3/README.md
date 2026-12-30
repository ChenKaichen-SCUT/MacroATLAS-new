# MacroATLAS RQ3 消融实验

**623 个原始问题，三组各一次。** Base、Base+A、Full 分别合法交付 440、528、539 题。A 净增 88 题，B 进一步净增 11 题。Full 仍有 84 题超时。

- [中文实验报告与三张主表](review/REPORT.md)
- [623 组配对](review/pairs.csv) 与 [362 个未交付槽位](review/exceptions.csv)
- [P1–P8 证明](proof/derivation.md)、[代码映射](proof/map.tsv) 与 [数据流审查](proof/flow.md)
- [计划和实施要求](plan/MacroATLAS-RQ3.md)、[冻结记录](freeze.json) 与 [计分定义](plan/scoring.json)
- [逐项验收](acceptance.json)、[归档复算摘要](recomputation.json) 与 [复算说明](REPRODUCING.md)

本分支仅含实验软件、证明、计划与脱敏结果。完整证据在本地。三组使用原始完整目标向量。所有超时、容量保护和不利的时间变化都保留。完整交付中有 1,188 份依赖 SAT4J 的否定回答，未对这些回答重新求解。

## 轻量复算

在本目录下执行，Python 3.13 标准库即可。

```bash
python3 -B post/tables.py review ../rq3-recomputed
python3 -B post/compare_light.py review ../rq3-recomputed
```

两条命令只处理脱敏记录。禁止用正式批次入口重跑已封条的槽位。
