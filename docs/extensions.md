# MacroATLAS v1 使用说明

从仓库根目录运行。构建和完整核验步骤见 [REPRODUCING.md](../REPRODUCING.md)。四个引擎读取同一个 JSON 和同一个原始 trace。以下本地示例与外部验收包独立，文件名相同也可能含不同的轨迹、目标或预算。验收结果须用外部包中的原始请求重放。

## 三种搜索方式

```sh
sh scripts/build.sh
RUN="$(mktemp -d)"
solve() { python3 scripts/solve_extensions.py --timeout-ms 120000 "$@"; }
solve --request examples/extensions/A04.json --output "$RUN/complete"
solve --request examples/extensions/A04.json --search fixed --b 2 --output "$RUN/local"
solve --request examples/extensions/A06.json --engine macro --output "$RUN/ports"
solve --request examples/extensions/C15.json --engine macro --search full --sample-quotient off --output "$RUN/lex"
for engine in atlas-b tiny smt; do
  solve --request examples/extensions/C15.json --engine "$engine" --search full --sample-quotient off --output "$RUN/$engine"
done
```

仅给总体规模上限 B 即可。省略策略和 b 时从 k=0 开始逐轮增加。二元字母表为空时 h=0，否则 h=B−1。full 一次求解 k=h。fixed 的有效上限是 min(b,h)，输出中保留 requestedBinaries，实际用量为 binaryUsed。只传 --b 隐含 fixed。fixed 必须给非负整数，其他模式禁止同时给 --b。规模只数不同的真实可达节点。即使两个节点的公式文本相同，仍然可以各占一个节点。

对于旧的 trace 界面，以下调用也会在不提供 b 时启动完整宏搜索。

```sh
CP="target/classes:lib/AlloyMax-1.0.3.jar:$(cat target/runtime-classpath.txt)"
java -cp "$CP" cmu.s3d.ltl.app.CLIKt --macro force --macro-debug "$RUN/cli" -f examples/extensions/A04.trace
java -cp "$CP" cmu.s3d.ltl.experiment.ExperimentMain --mode macro --file examples/extensions/A04.trace --output "$RUN/experiment"
```

前者支持 --macro-search 和 --macro-max-binary，后者使用 --search 和 --b。旧清单的显式固定上限继续生效。旧的 analyze(task,b) 重载仍是固定域接口。程序化新入口用 RecognizedConstraintAnalyzer.compile(task) 构造预算无关的问题，再由 Search.run 实例化各轮。需要新 JSON 优先级时使用 solve_extensions.py。原始 CLI 的 off 与旧式 auto 兼容行为独立于本次验证，验证使用强制宏求解。

## 输入样例

以下为 [C15](../examples/extensions/C15.json) 的紧凑表示。trace 相对于 JSON 所在目录解析。schema 和 B 均为整数。第四段 [3] 加一列 AP 得到 B=4。旧式深度 d 的换算为 2^d−1 加 AP 数。正负样本分列于前两段，状态由分号分隔，双冒号后指定从零开始的循环入口。入口恰为长度时最后状态停留。以第一条样本的首状态确定 AP 宽度，缺列补假，多列裁剪。

```json
{
  "schema": 1, "trace": "C15.trace", "B": 4,
  "optional": {"And1": "And"},
  "objectives": [
    {"kind": "retain-ports", "items": [
      ["And0","L","And1"], ["And0","R","x0"],
      ["And1","L","x0"], ["And1","R","x0"]
    ]},
    {"kind": "min-count", "op": "F"},
    {"kind": "min-size"}
  ]
}
```

```text
1::0
---
0::0
---
&,F
---
[3]
---

---
one sig And0 extends And {}
fact { root = And0 }
fact { #(F & childrenAndSelfOf[root]) = 1 }
```

### 结构和计数

| 形式 | 语义 |
|---|---|
| one sig Until9 extends Until {} | 按声明确定类型，旧式名字为完整类型名加十进制后缀 |
| root in Until，root = Until9 | 分别限定实际根标签或根身份 |
| Until9.l = x0，Until9.r = F12 | 直接有序孩子。一元 .l 是 C，.r 非法 |
| x1 in childrenOf[Until9] | 严格后代，可跨私有一元链 |
| F12 in childrenAndSelfOf[root] | 根可达，允许是根 |
| no l & r | 每个二元节点的直接孩子不同 |
| all n: DAGNode &#124; lone n.~(l+r) | 至多一个不同父节点。将 DAGNode 换成 DAGNode - Literal 时排除 AP |
| all n: Neg &#124; n.l in Literal | NNF 只约束否定的孩子 |
| #(F & childrenAndSelfOf[root]) >= 2 | 真实可达 F 的个数，支持 =、<、>、<=、>= 和非负十进制整数 |

上述子句可以分块或用 and、&&、隐式合取连接，支持 //、-- 和块注释。固定量化式作为整体解析，保留 CNF、DNF、命题和旧的 Peterson、Voting、Robot、Weakening 与固定外形模板。NNF 可以包含 U。命题、CNF、DNF 及指定布尔子树的字母表仍排除时序算子。被任务排除的签名无法引用。声明必须由根等式、显式根可达及已知可达节点的直边或后代闭包证明可达。仅历史 Robot 的两套修复声明按既定可选身份降级。其他没有可达性依据的声明返回 UNSUPPORTED。硬约束矛盾由求解器判定。

### 可选身份与优化

- optional 指定可缺失的具名算子节点。活动名字必须是不同真实对象，AP 按唯一标签绑定。硬子句不能引用可选身份。
- retain-pairs 的每项为 [source,target]，按有向直接父子对计一次。retain-ports 的每项为 [source,role,target]，按一元 C 或二元 L/R 计分。所有二元算子保留顺序。完全重复项去重，同一旧端口目标冲突则拒绝。空集合合法，未激活的端点得零。
- max-count 和 min-count 的 op 使用 Neg、X、F、G、And、Or、Imply 或 Until。显式 objectives 必须非空且以唯一的 min-size 结尾。省略时自动识别旧 maxsome[2] 父子对修复并追加最小规模，否则只优化规模。禁止混合新旧目标，拒绝未知及重复字段。
- 按列表从前到后优化。每一级先保留整轮 B 域，在前级最优等式下用可行性查询排除更优整数。扩展使用精确分阶段 SAT 或 SMT，旧版的有界 SAT 和加权 MaxSAT 保留用于旧固定任务。Tiny 直接比较完整向量。

## 如何读证据

每次写入新目录。request.json 和 input.trace 保存原始字节，result.json 记录两份 SHA-256、模式和实际后端。analysis.json 给出编译信息。round-k 目录保存模型、queries.jsonl、解码和本轮 result.json。宏目录另含 fibers.txt。SAT 与 SMT 的严格更优阈值被判无解，或锁定值达到数值极界，才可锁定该层。Tiny 记录穷举覆盖。输出 DAG 从孩子到父节点，根在最后，重复下标表示共享。bindings 只含活动非 AP 身份。counts、hits、objective 均来自实际见证，既可核对节点数也可逐项核对得分。

| 返回状态 | 调用约定 |
|---|---|
| OPTIMAL、UNSAT | 退出 0。domain 为 FIXED 或 FULL_B。UNSAT 无见证及目标 |
| INVALID_INPUT、UNSUPPORTED | 退出 0，并在 diagnostic 给出语法、类型或片段边界原因 |
| TIMEOUT、UNKNOWN、ERROR、VERIFICATION_FAILED | 非零退出，未证明最优或无解。超时涵盖整个请求 |

宏求解的第二层默认开，其他引擎传 off。关闭第二层仍构造全局 fiber 表。等价保证、停止条件、强 Until 见证及状态数量上界见 [理论补充](../theory/extensions.tex)。任意 Alloy 函数、谓词、可观察私有节点的附加关系和枚举全部并列最优公式均不在保证范围内。
