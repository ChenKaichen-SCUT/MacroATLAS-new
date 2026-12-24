# RQ4 验收记录

| 阶段 | 结果 | 可审核证据 |
|---|---|---|
| G0 环境与后端 | 已完成。目标频率有偏差。原生 WCNF 调用在探针上实测，正式 A 均在查询前报错 | [环境与依赖](protocol/fingerprint.json)、[后端与探针](protocol/preflight_summary.json)、[观察器 A](protocol/observer-A.diff)、[观察器 S](protocol/observer-S.diff) |
| G1 模型 | 完成分级，1 T、2 X，0 P。算术版程序与参考图比较，未使用数据结构版映射推测另一版本的整数 | [42 个工件](inventory/inventory.csv)、[组件](inventory/components.csv)、[m217 关系](inventory/m217/relation.json)、[m34 分歧](inventory/m34/source_replay.json)、[m85 分歧](inventory/m85/source_replay.json) |
| G2 公式与轨迹 | 60 条性质均完成等价改写检查和双向存在性判断。18 个包均通过原长与等长一致性及原生解析回读 | [性质](inventory/properties.csv)、[词与分区](inventory/words.csv)、[样本组成](protocol/samples.csv) |
| G3 缺陷与空洞 | 3 个补全、3 个修复，每包有合法参考。每个损坏式都有区分行为和仍正确的行为 | [任务](protocol/tasks.csv)、[故障与参考](private/m217/)、[18 个参考见证](inventory/reference_witnesses.json) |
| G4 预检与计划 | 28 次工具调用，C01–C10 通过。P1、P2 的改名与反转声明顺序检查均通过。修正目录访问权限后重新预检 | [实测摘要](protocol/preflight_summary.json)、[修正范围](protocol/revision.json)、[冻结计划](protocol/plan.json) |
| G5 串行派发 | 正式版 45/45 个键有且仅有一份回执。第一次隔离实现的 12 个终态和 1 个中断不进入结果 | [预登记顺序](protocol/schedule.csv)、[终态与时间](reports/results.csv)、[派发程序](reproduce/dispatch.py) |
| G6 独立盲验 | 检查 13 个候选的 26 个方向。5 个失败均能重放错误拒绝，未决 0。修复未产生可检查候选 | [产品与反例](validation/)、[配对](reports/paired.csv)、[逐题去向](reports/outcomes.csv) |
| G7 重建 | 从原始回执复验全部 9 份 M 证书，重建 11 个统计文件和 18 个清点文件。配套计数脚本与复算结果一致 | [复算记录](reports/replay.json)、[重放脚本](reproduce/replay.py)、[公开包核验](reproduce/verify_public.py) |

## 异常和处理

- 原始映射冲突、源程序拒绝和日志差异保留在数据资格表。没有修改程序、填充自环或用官方性质答案生成训练标签。
- 计数器的测试用合成回执覆盖漏行、重复、错种子、混级，均被拒绝。第一次生成时发现套件 CSV 含 UTF-8 BOM，读取表头时显式去除。S 的 Sample 默认列表在多次解析间共享，预检适配器现为每次回读创建空列表。正式学习始终单独冷启动。
- 第一版调度器的工具输出目录已私有化，但进程标准流的路径可猜测，权限过宽。发现后停止整块，不将已完成的部分结果混入正式表。没有发现实际访问证据。第二版隔离组、收紧权限并分离临时目录，在每次启动前用实际 UID 检查读取限制。两版的训练文件、种子、调用清单及预算完全相同。历史版本可从本分支的第一个 RQ4 提交检查。
- 正式 A 在 18 题上均输出栈溢出。另用一个不含工业数据的受控输入核对原版和观察版。首次搭建这个诊断环境时，紧凑 JSON 的空格差异导致未复制原版目录，启动程序前即失败。修正识别方式后两版在同一合成输入上都报告相同错误。该诊断不计分，未重跑正式任务。
- 恢复 VM 文件时普通用户不能保留客机 UID。回执逐文件 SHA-256 均匹配，访问控制取自客机执行时的检查。运行器没有修改主机 WSL 配置或安装系统包。
