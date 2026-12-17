# R6-CORRECTNESS 联合复核结论

**PASS_SCOPED**，本次合同明确范围内无已知未解决正确性问题。起点 5f3d225，最终代码 [4407a74](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/4407a749e6f175dca9c0e8fdd40ff06900a4cf89)。候选树与快照见 [candidate.txt](candidate.txt)。其后的交付仅在 artifacts/iterative 增加记录。完整变更可由 [两版本之差](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/compare/5f3d225d041a2b0c19ce4da66c4cfe9cd4df0153...4407a749e6f175dca9c0e8fdd40ff06900a4cf89) 检查。

在 atlas-release + final-scope 主路径及 paper-cost、first-sat、fixed、findAny、expected、L4 分流上审查 G1–G9。证据索引为 [初审](review.md)、[规则](rules.tsv)、[正向路径](paths.tsv)、[反向函数](functions.tsv)、[独立命题](../../theory/iterative/obligations.psv)、[证明和勘误](../../theory/iterative/corrections.md)。77 条中 64 条核过证明与实现，8 条保留有限验证，3 条依赖可信组件，2 条只作源码审读。253 个参照函数或入口全部定位，新增 8 个。按首次偏离及必要前提将 26 项调查区分为 21 个修复项与 5 个证伪疑点，详见 [台账](issues.tsv)。没有用通过率推断一般可靠性。

## 根因、最小反例与判据

命令列取 [复现表](commands.md) 编号。各行的反例、原判和当前判分别存于同名测试与 logs。除标明的调用层故障外，均从六段单点样本和明确约束开始。多项分歧可能共用一个输入。首诊顺序仅确定复合错误诊断，不改变合法表达式的真值域。

|ID|最小区分与旧行为|首处偏离及归因|预期和修复后行为|命令|
|---|---|---|---|---|
|R6-NEG|比较右侧 not 或 !，生产 [1]，源核验拒绝|Grammar.binary 绕过否定层，P01 实现|比较链在否定内，外围合取在外。直接和 JSON 的四式均 [1]|N|
|ORDER|foo[univ]，两边先查不同错误|validate.infer、compile_bytes 的校验顺序|先查头与元数，非法调用统一 INVALID_INPUT，合法头上的越界实参仍 UNSUPPORTED|D|
|PREFIX|F + some univ，先报越界掩盖错误前缀|Parser.expr、Grammar.atom，类型前提|无可能产生关系的直接布尔前缀按非法拒绝，130 个变体分歧归零|P|
|P-IO|缺失 trace 原报输入非法|solve 将 OSError 包成源错|BACKEND_ERROR，不能认证未取得的字节|D|
|DIRECT-R|直接语法错后删除 request.json 仍通过|verify 只在文件存在时比较|头和词法已过则必须有正确合成信封|D|
|BIND-LOG|input.trace 指回被验目录仍声称外委托|verify 缺独立性检查|请求、引用及 CLI 配置必须来自外部文件|F|
|POOL|修改返回直方图导致第二次核验失败|all_graphs 泄漏可变缓存|交付独立副本，后续判断不变|F|
|ARRAY|空映射冒充静态排除的空轮列表|verify 的真值检查|显式数组类型，不符拒绝|F|
|CLOCK-LOG|推迟末 RETURN、放大轮时长或超期限仍通过|verify 未核内外区间|检查单次、单轮、总费用与完成期限|F|
|OVERLAP|三轮中间长度超过邻居空隙 1 ns，首审 A 仍能通过|verify 及 P13 充分性缺口|schedule 计算全局可安排性与最短跨度，拒绝矛盾区间|I|
|DURATION|后端报单次 121 秒而真实派发短得多，生产仍给判定|Run.decide 未检查上限|回包费用不得超过实际发送接收间隔|W|
|FRAME|UNSAT 带赋值被当成无解，残帧写双终态|Run.decide 先写 RETURN|先查完整结构、类型、栈、赋值和时间，失败只留 FAILURE|F|
|FAIL-TAG|异常载荷 UNSAT 被原样发布|solve 错把状态字符串当证明|只允许非判断失败态|F|
|OPTS|显式空开关回到默认，未知引擎抛 KeyError|config、solve 的缺省与取值顺序|仅未指定补缺，非法配置在派发前报告|F|
|EMPTY|空字母最后一个图后不再轮询|domain.tiny 空积层无检查|每层也检查时限|F|
|CARRY|首轮中断时末轮记零，控制派发前已计数|Run.fixed_scope、execute、solve 计量边界|按最近已开启轮和落盘 START 计，失败与返回分开|F、G|
|REPLAY|重放返回整数 1 被当成成功|verify.consume 宽松相等|仅接受明确 True 或约定的无异常无返回值回调|T|
|ROUTE|去结果标签可落到旧拒绝分支|verify_source_certificate.verify 的分派|联合检查命令，阻止协议降级|T|
|TRANSFER|回包半行、负数、重复编号仍可传递|Alloy.execute 行格式过宽|完整非负行、唯一编号，错误撤销会话|T|
|CLOSE|自有进程退出错误丢结果，手动中断只剩 START|solve、Alloy.close 的终态次序|先清理再发布，中断有记录并向上传播|T|
|BORROW|显式假值工作者可能被替换，首修还因构造器被替换覆盖 UNKNOWN|solve 所有权判断|按 None 和有无实际清理能力处置，不回退|T|

原始输入拒绝、语义错误、资源/协议失败分别处理。P-SORT、OBS、TIME、ENC、COVER 是独立疑点，审读的前提和区分证据见 review.md。对原 P06 例句修正了“去掉头观察后其余坐标相同”与“头测试同值”的混淆。没有改变 strong Until、图域、两层商、代价、提升和早停的数学目标。修改的英文段落在 [validation.tex](../../paper-round6/validation.tex)，既有 PDF 保持历史字节，本次未重新排版。

## 实测与终审

- 历史 R6 的 134 项中有 112 处分歧，15 正 4 负的手写组有 13 处核验失败。当前两组均无差异。另有 38 组边界、1530 个语法交叉项及 5776 个扩展组合。各组有重叠，不加总为不同根因。
- 位置与模型的独立对照包括 4740 个 Until 位置、41866 个无 X 位置、9342 个含 X 词表位置、17024 个赋值及 22621 个区间积。见 [laws](laws)、[points](points)、[overlap.new](overlap.new)。[mechanisms](mech.final) 保存每次实宽、字典和映射、保留字母、实际查询真值、锁与向量。
- [A1](A1.md) 发现中间轮时间矛盾，保留 FOUND。修复后仅用同一新快照 [A](A.md) 反查证明、[B](B.md) 生成八类新挑战、[C](C.md) 干净构建及六类单点破坏，均 CLEAN。见 [终审顺序](views.tsv)、[工具复核](final-check)。
- [调用账](calls.tsv) 统计最终留存的 G 机制批、B、C 各次独立执行，不计复制后变异、源枚举复核、重放和调试重复。以实际原信封与 trace 两个 SHA256 拼接再散列区分输入，配置以选项 JSON 去重。无读入即拒绝者不虚构输入。73 次试验，30 组字节输入，26 组选项，129 次主派发中有 18 次为故障桩。真实主调用 111 次，分别为 Macro 90、ATLAS-B 2、SMT 7、Tiny 12。另记控制扫描开始 3 次，其中一次定向中断。G 部分 9 个输入、19 种选项、28 项配置及干预。B、C 新做真实主调用 24 次。另有一次旧包 10 配置 24 个模型的独立重放。此前同一 28 项微题批为修正计时上限运行过一次，另存 mech.jsonl，未计入上述留存验收总数。全部阶段原始实例学习、正式性能实验、历史全矩阵、意外失败及静默跳过均为 0。
- [运行证据](runs.zip) 保存 G、B、C 的原始输入、模型、证书、破坏副本和干净构建日志。原始包见 [tests/iterative](../../tests/iterative)。使用 [脚本说明](../../tests/iterative/README.md) 复现。

## 结论边界

适用范围是批准的 R5.1 图语言及 R6 修订、指定作用域与预算。语言外结构、一般 Alloy 命令和完整旧 L4 证明不在新增结论内。模型归属复用构造器、关系和电路，下层执行需信任 Python、JVM、文件系统、计时、翻译器及 SAT4J/Z3。未穷举的大域负结论以精确后端为前提。日志不能认证物理历史。Robot 的大界仍可能触发容量拒绝。未作资源或性能结论。
