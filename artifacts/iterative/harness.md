首次 reading.py 的外层适配未纳入 UnicodeEncodeError。旧 read_bytes 对孤代理直接抛出，旧证书层按 ValueError 拒绝。测试补齐旧接口转换，新接口要求 Invalid。遮蔽表手工下标最初漏了第一个竖线（草稿 9→3,11/13→7）。逐词编号 fact0 {1 all2 root3 :4 root5 |6 all7 root8 :9 root10 |11 root12 =13 root14，故 10→3、12/14→8，错绑到外层或自己均会失败。独立语义不变。

faults.py 初稿用第 3 次读钟模拟最后候选后的到期，实际命中图内电路轮询，非目标分支（faults.old）。改为在原图验证返回后才切换时钟，旧代码完成空层未发现超时，新代码在空层检查处中断。

A1 修订后仅撤掉单轮包含检查时，新增的全局可安排性检查仍会在 round overlap 拒绝，reversal 第二次运行报告两侧 round time span / round overlap。单轮内它蕴含单轮包含，故原变异已无效。保留正式代码两条检查、原期望与旧输出，仅在隔离变异副本同时撤掉同一前提的两个实现，仍须准确出现 impossible clock。
