# correctness-constrained 测试分流

本轮以 a7836ff 为历史入口。实际白名单为 [correctness-constrained.json](../scripts/correctness-constrained.json)，每个 JVM ID 精确到测试类与方法，Python 精确到模块、类与方法。构建通过 Maven 属性传入 JVM 列表，完成后从 Surefire XML 逐一比对通过、失败、错误、跳过和总数。Python 仅装入白名单，检查退出码、逐项 ID、ok 与总数。故障测试允许在测试名和最终 ok 之间写诊断。项目内第二次合同检查单独统计，不叠加到唯一 ID 数。

| 历史位置或内容 | 本轮处理 | 本轮验证的性质 |
|---|---|---|
| test_125_plain_cases_match_frozen_reference | 未执行。125 条 small/plain 求解和历史 RQ1 CSV 抓取保存在 [历史文件](historical-tests/test_rq1_exact_smt.py.txt) | 生成约束图的全部 b 前缀、SMT 固定域、36 组四方差分和修复优先级 |
| test_one_certified_case_per_official_profile | 未运行旧输入，包括 5to10Traces/0000。只复用六种有约束轮廓的源约束，另外构造单点样本和小界 | test_derived_cases_cover_each_official_constraint 核对 Voting、Peterson、RA、RR 与两个 Weakening |
| 0154 的原始与适配字母表求解 | 只读检查两个版本是否启用 U。历史求解版本保存在 test_strong_until.py.txt | 有序固定左右、当前见证、循环失败、嵌套、共享及保留优先 |
| CompactEncodingTest 的 0053 与 0075 | 不构建这两个 plain 的模型。原断言见 CompactEncodingTest.kt.txt | G 根与 B=16 的合成单点输入保证全局目录超过 100，保留样本商压缩至不足一半与实际解析断言。F 根下 129 个互异十位输入共 1,290 个原位置，局部位置 10，每种规范形状恰有一份语义，检查构造与解析 |
| NeutralProfileExperimentTest.neutralProfileStillLearnsTheSameSmallFormula | 标记 historical-plain，不做无约束学习。其他两项仍执行 | 检查中性状态标记、非法字母表拒绝。独立的受限自动机和两层商保留检验覆盖求解 |
| check_until.py 的 future、small-size、small-binary | 指定 Until0、左右顺序和端点 | 同一输入交给有序枚举、Z3、Macro、ATLAS-B。分别隔离前缀、预算和二元数 |
| MacroDifferentialTest 与旧启动、解析、提取、搜索单测 | 在微型实例上指定可区分的根算子、NNF、可达 AP、名字或端点，保留空输入和纯真值单测。禁止把真实 plain 改成恒真约束 | 区分接入、恢复、检查失败、界不足和同父重复。旧例有多个同分 G 根时指定 x0 可达，保留原见证断言 |
| check_extensions 的合取生成 | 对需要无条件生效的完整 universal 先分组。独立原文验收保持原字节 | 防止测试生成器把后一个硬约束错误送进可空域 |
| round2_study 的 K03、K14 预热与重复计时 | 未执行。保留 off、catalog、delta、both 和 classic/enhanced、SMT fresh/incremental 成对比较 | 核对相同目标、轮次、改善与继承以及实派调用。无重复性能结论 |
| 623 项输入清点，两个字母表 | JVM 的 ExtensionContractsTest、StrongUntilTest 与 Python 的 test_extensions、test_strong_until、test_rq1_exact_smt 只读哈希、解析、类型或字母表 | 对真实数据的求解调用为 0。485 个 plain 不进候选。138 个有约束候选以 original_sha256 重新核对 |
| run_experiments.py 的混合默认任务、翻译与批量 SMT | [历史实现](historical-tests/run_experiments.py.txt) 单独存档。运行入口只列计划 | 原始路径白名单、穿越、摘要、移除约束、注释和不可识别谓词，坏选择在分派前整体拒绝。临时假执行器核对 |

精确旧版可由 `git show a7836ff:<path>` 取回。历史快照用 .txt 后缀，避免测试发现误执行。此前轮次的日志、测试规模和历史混合集结论均以相应冻结版本为准。第三轮不沿用旧轮的通过数。
