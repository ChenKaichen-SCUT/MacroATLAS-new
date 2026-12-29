# G2 数据流审查

逐函数位置和文件哈希见 locations.tsv，Run 及入口调用点见 calls.json。两侧补丁只生成 search.py，差异清单与真实 build_id 见 variants/whitelist.json。以 map.tsv 的函数名关联。检查范围为从 solve_extensions.main 的唯一入口到 solve、Run.execute、会话和终态的可达路径。构建时做 AST 一致性与调用点检查，以下为人工约束推理。日志无法单独证明没有未记录的读，因此静态结论标记 source-audited。

|状态|写入和允许来源|读取与隔离依据|
|---|---|---|
|a, p|execute 只读 /input/original.trace，load 只取采样、字母、作用域、约束和目标，allocate 一次|各次 layout、construct、verify 使用同一引用。参考式没有进入分析。只读挂载的 /study/M 仅含该臂，驱动不传任务表、标识、家族、散列或历史|
|k|BASE 初值 −1 不改。A_ONLY 的 k₀ 只由 start−1 设置，每轮显式回填。FULL 仅在完整阴性后更新|region、floor、check_sat、first、lex 和 outside 取当前 f，终态 prior 排除与当轮空证据分开|
|prev|两个副本每次求解前赋 None，不写历史。FULL 写闭合记录|decide 只有差集基础才读取 m 和 gains，begin_prefix 的冲突守卫只在有 prev 时比较。A_ONLY 的 first 不取旧 m|
|best,seed|副本均由本轮可行基础命中后 lex 产生，空即 None，A_ONLY 继续时删除|闭合时提取向量与 fromCall，下一轮不能取旧值。FULL 允许在 DELTA 阴性后审查旧达到者|
|transferred|只由 B07 对当前 f.update。A_ONLY 用 MappingProxyType 保护静态顶层并创建新 dict，显式 pop|只被 ceiling 读取，A_ONLY 当前轮过后无引用路径。BASE 不做分层。FULL 的 f 可持续保留|
|transfer|first 入口重置，满足投影条件才赋值|只给 step 取证。跨轮生效的是 FULL 的 transferred 与 proofIds|
|attained|进入 first 清空，只有上层排除且实际命中 t 才真。BASE 固定假|lex 用本轮新种子锁首层，价格使用锁定收益及整个前缀的下端|
|proofIds|中性分配根或静态根；A_ONLY 逐轮复制列表，B07 用拼接生成新列表；FULL 可再追加空证据摘要|PLAN、region、layer、locks 与证书引用。上界列表由 optimistic 先 copy，price、layer、outside、query_literals 只读嵌套表，生成层与证明时均不以原地方式更新表。静态归档与当前父链另行比对|
|after,incumbent|decide 仅按有效基础取值。BASE 只从 execute 进 FEASIBLE，A_ONLY 的 first 固定且断言 FEASIBLE。全部 lex 只调用 LEVEL|query_literals 仅在非空时加入活动下限及严格改善，check_sat 复核。旧函数 inherit 在副本不可达|
|locks|begin_prefix 新建空锁，lex 的局部锁从空开始|仅 LEVEL 传此前全部锁和当前阈值，旧目标不能进入新会话|
|layer.base|BASE 不产生；A_ONLY 必为 FEASIBLE；FULL 视上一轮状态选择|first 的 CAPPED 与 REWARD 均绑定基础，LEVEL 使用默认 None。B07 不接受 DELTA|
|history, high, levels, stats, by|begin_prefix 清历史与游标并重新建模，END 重置后端，关闭后释放模型|阈值缓存在新 Program 中，REUSE 只查同轮。steps 仅提供长度、终态绑定和导出；旧调用号只作计数、引用和传输。任务级时钟不重置|

BASE 的 neutral_targets 只进行声明遍历，不经过 derive、analysis 或任何静态上界函数。空性由 current_negative 多轮通用校验替代原先“仅首轮 FEASIBLE”的前提。end.json 与原代码一致，两副本另由 stepHash、session、allocation、negative 和 locks 绑定完整覆盖。原来的生成门、子句、传输、恢复、监视器、退出与释放逻辑均保留。独立图解释器的可达函数仅 parse、identity 与 assess 及其直接依赖，禁止调用 interpret 或任何求解入口。
