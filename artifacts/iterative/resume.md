# 恢复审查

- 当前源码起点和工作副本为
- 当前候选树、快照标识及与上次的差异为
- 最近一项已独立确认的结论及证据为
- 仍未关闭的编号和最小反例路径为
- 下一个可能推翻当前结论的条件为
- G1–G9 与 A/B/C 的进度为
- 下一条命令、工作目录和判据为
- 外部限制及已试过的替代方法为

续接时先核对版本、台账和输入，跳过 init。已变动的依赖重新核验。所有尚无证据的项保持未决。

- 自 5f3d225，implementation/main @ c393c3e93ad3ba60d1016e5b949506a6a1464819 加入 [['P-SORT', 'G1/LEX TYPES NONE 源词法及匹配、空关系、分类'], ['P-IO', 'G1 G8 G9 SOURCE 传输失败被当成语法错误'], ['OBS', 'G2–G4 ROOT DEMAND PRIVATE 位置、空域与外界'], ['TIME', 'G5 PROFILE8 UNTIL 轨道与X'], ['ENC', 'G6 POINT QUERY SYMBOLIC 赋值投影'], ['COVER', 'G7 BOUNDS DELTA CACHE SEQUENCE'], ['BIND-LOG', 'G8 SCHEMA DIRECT 证据与外部身份、容器及缓存'], ['CLOCK-LOG', 'G8 EVENT 时限及计费可行性'], ['FRAME', 'G9 UNCERTAIN 事件写入前缺少完整性验证'], ['OPTS', 'G9 ENTRY INVOKE 选项缺省覆盖错误值']] 关闭 [['R6-NEG', 'neg.new']] 未结 P-SORT,P-IO,OBS,TIME,ENC,COVER,BIND-LOG,CLOCK-LOG,FRAME,OPTS G1 继续，终审未开始。原/现见 neg.old/new 及 diff、semantics。下一条 sed -n '240,493p' method/release/frontend.py

- 自 5f3d225，implementation/main @ c393c3e93ad3ba60d1016e5b949506a6a1464819 加入 [['ORDER', 'G1 P01/P13 read_bytes.validate versus Types.__init__ 不同的错误优先级'], ['DIRECT-R', 'G8 P01/P13 direct envelope 在语法错误时可漏'], ['CARRY', 'G9 P12/P13 部分轮及 expected 中断未结计费'], ['POOL', 'G8 P13 all_graphs 返回可变缓存污染后续委托']] 关闭 [] 未结 P-SORT,P-IO,OBS,TIME,ENC,COVER,BIND-LOG,CLOCK-LOG,FRAME,OPTS,ORDER,DIRECT-R,CARRY,POOL G1 class.old 见混合错诊；G8-G9 暂待。

- 自 5f3d225，implementation/main @ be74fe8683ac7ce4ba5541d0381af245df5457f7 加入 [] 关闭 [['P-SORT', '-read.new'], ['ORDER', 'read.new'], ['DIRECT-R', 'read.new'], ['P-IO', 'read.new']] 未结 OBS,TIME,ENC,COVER,BIND-LOG,CLOCK-LOG,FRAME,OPTS,CARRY,POOL 原 read.old, class.old，参见 reading.py。G1 初审后继续 G2–G6。下一命令 python3 -B tests/round6/laws.py "$R6" （仅局部）。ABC 未开始。

- 自 5f3d225，implementation/main @ 7264214a781a1988b3bb40dadf9411d9a0963e22 加入 [] 关闭 [['OBS', '-laws'], ['TIME', '-points'], ['ENC', '-points']] 未结 COVER,BIND-LOG,CLOCK-LOG,FRAME,OPTS,CARRY,POOL G2–6 反例与覆盖见 pointwise.py, laws 及前提审计。G7 检查 IMPROVE/INHERIT 和时钟。下一条 python3 -B tests/iterative/faults.py "$E/prev" --old。终审未开始。

- 自 5f3d225，implementation/main @ 20dc632b9fba9f400cd6639e6177b5a161aa215a 加入 [['ARRAY', 'P13 SCHEMA 空映射冒充轮列表'], ['EMPTY', 'P11 UNCERTAIN Tiny 空层无时限轮询'], ['FAIL-TAG', 'P13 EVENT MissingDecision 携带 UNSAT 泄露为结论']] 关闭 [] 未结 COVER,BIND-LOG,CLOCK-LOG,FRAME,OPTS,CARRY,POOL,ARRAY,EMPTY,FAIL-TAG G7–9 见 faults.baseline，下一步修 P13

- 自 5f3d225，implementation/main @ 617f4de64732da552286a5fef8082efb58c76977 加入 [['PREFIX', 'G1 P01 非布尔右项前缀和不支持项叠加，二轮差分'], ['TRANSFER', 'G9 传输复用、半行、失败清理与绕过模式']] 关闭 [['POOL', 'faults.new'], ['ARRAY', 'faults.new'], ['BIND-LOG', 'faults.new'], ['CLOCK-LOG', 'faults.new'], ['FAIL-TAG', 'faults.new'], ['FRAME', 'faults.new'], ['OPTS', 'faults.new'], ['EMPTY', 'faults.new']] 未结 COVER,CARRY,PREFIX,TRANSFER G7–9 faults.py 旧 faults.baseline。复核发现混合非法前缀诊断，G1 回队。下一步 python3 -B tests/iterative/cross.py。终审未开始。

- 自 5f3d225，implementation/main @ efce771f38c574cf4e2188941cc109cb09c161d2 加入 [] 关闭 [['PREFIX', 'cross.new']] 未结 COVER,CARRY,TRANSFER 旧 cross.old, 扩展 cross.more，130 种首诊分歧消除。G7–9 继续。下一步 python3 -B tests/iterative/mechanisms.py "$E/run" "$KIT" "$E/r6"。终审未开始。

- 自 5f3d225，implementation/main @ 298e14f9948c58695583603c58e5a7f6267eb880 加入 [['CLOSE', 'G9 P13 自有工作进程关闭异常时可能遗失全部结果'], ['ROUTE', 'G9 P13 Versioned 首诊被强制交给 L4 或空命令'], ['REPLAY', 'G8 P13 回放返回整数 1 冒充成功，委托边界']] 关闭 [['COVER', '-mech.jsonl'], ['CARRY', 'mech.jsonl']] 未结 TRANSFER,CLOSE,ROUTE,REPLAY G7完成，G9复核。采用 tests/round6/decisions.py --mutations 专用控制通过。下一条 python3 -B tests/iterative/transport.py "$E/pre" --old。终审未开始。

- 自 5f3d225，implementation/main @ 4159b9ff8231ddf80eca51428f1520a6b42f3f49 加入 [['BORROW', 'G9 关闭路径类型判断在构造器替换时覆盖原 UNKNOWN；transport.new 最末借用控制失败']] 关闭 [] 未结 TRANSFER,CLOSE,ROUTE,REPLAY,BORROW 终审前测试。下一命令 python3 -B tests/iterative/transport.py "$E/posttransport2" "$KIT"

- 自 5f3d225，implementation/main @ 7bfe6c0b139e5e2cb415e15b240201cf15b3a8e0 加入 [] 关闭 [['TRANSFER', 'transport.fixed'], ['ROUTE', 'transport.fixed'], ['REPLAY', 'transport.fixed'], ['BORROW', 'transport.fixed'], ['CLOSE', 'transport.fixed']] 未结  tests/iterative/transport.py 已复核旧版、阶段版与修复。ABC 未启动。下一项核对判定耗时与缓存归属。

- 自 5f3d225，implementation/main @ 7bfe6c0b139e5e2cb415e15b240201cf15b3a8e0 加入 [['DURATION', 'G8 G9 P13 search.Run.decide 接受正耗时大于派发跨度，checker 拒绝']] 关闭 [] 未结 DURATION 见 time-leak。下一项前移时间下界。

- 自 5f3d225，implementation/main @ a78cb92417f27c32c320a3e9dc9ba111919018bf 加入 [] 关闭 [['DURATION', 'duration.new']] 未结  主路径变动后 mechanisms.py 全部受影响回复复核见 mech.final。下一项重建双向索引并冻结独立挑战，终审未开始。

- 自 5f3d225，implementation/main @ 3cb7a1142a0e898594e535f8dac781c067c0410b 加入 [['OVERLAP', 'G8 P13 verify 多轮计费总量正确但中间轮不可能放入相邻事件间隙']] 关闭 [] 未结 OVERLAP A1 FOUND e746235c…，证据 A-clock-probe，B/C 未执行。下一命令 python3 -B tests/iterative/overlap.py "$E/latest" "$E/move1" --old。

- 自 5f3d225，implementation/main @ 4407a749e6f175dca9c0e8fdd40ff06900a4cf89 加入 [] 关闭 [['OVERLAP', 'overlap.new']] 未结  初审重开修复后 22621 时间安排与 23 完整微型证据、隔离撤销复核。首次 A FOUND 保留。下一条 python3 -B tests/iterative/index.py "$WORK" 后新候选自 A 开始。

- 实际起点 5f3d225d041a2b0c19ce4da66c4cfe9cd4df0153，实际终审提交 4407a749e6f175dca9c0e8fdd40ff06900a4cf89，树 a3af2d3df2636c0ddde17d0d6281e86ac86a6195，快照 c0996faed736b8477ec394a131276f6c917c0bf1b84260ad8db5570fb93ec86e。首份 A FOUND 及 first/ 保存；同一新快照 A、B、C 依次 CLEAN。21 项 VERIFIED、5 项 REFUTED、0 未结。最小反例与命令见 README.md、commands.md 和 tests/iterative。下一条在仓库根目录执行 python3 -B "$KIT/tools/progress.py" check artifacts/iterative，并核对交付变动仅为该目录及远端 HEAD。不得再次 init，若变动有效输入则须重新冻结。
