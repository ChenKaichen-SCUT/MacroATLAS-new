# Strong Until audit and validation

The implementation extends the candidate alphabet while keeping the optimization
domain bounded. The [two-page supplement](theory/strong-until.pdf) proves the
unique lasso valuation and the extension of the replacement argument. Build it
with `cd theory && latexmk -pdf main.tex`. The shared theorem source is
[strong-until.tex](theory/strong-until.tex).

## What changed

Paths under `macro/` refer to [the Kotlin implementation](method/src/main/kotlin/cmu/s3d/ltl/macro).

| Path | Finding and treatment |
| --- | --- |
| `samples2ltl/TaskParser.kt`, `constraint/BinaryOperator.kt` | The existing mapping already gives `U` arity two and Alloy name `Until`. Use the input alphabet verbatim. |
| `search/RecognizedConstraintAnalyzer.kt`, `MacroConstraintPlan.kt` | Remove the task rejection, binary filter and plan ban. Resolve root kinds and numbered declarations from operator names. Reject excluded signatures, mismatched numbered prefixes and unsupported facts. |
| `analysis/MacroEligibilityAnalyzer.kt` | Check membership of the selected binary alphabet. Until is eligible when permitted. |
| `kernel/`, `fiber/`, `unary/` | All binary nodes already cut unary paths. The two ports keep their order and the same target may be shared. The alphabet of edge words stays `!,X,F,G`. An occurrence of U in a unary word is an arity error. |
| `constraint/` | The product and minimization include the ordered U transition. ATLAS NNF permits U with valid children and forbids negation of a compound. CNF, DNF, propositional subtrees, Boolean holes in fixed templates and the Boolean weakening bodies still forbid U. A Peterson outer shape alone allows temporal arguments. The neutral profile control remains X-only. |
| `search/MacroAlloyModelBuilder.kt` | Compute `V = R + (L & next.V & future.R)` for every selected U and trace. L and R are the two edge outputs. The reflexive future includes the current position, and every successor stays within its own trace. Without the final guard a left-only loop could justify itself. The `U0`, `U1`, ... atoms of signature `Unit` are cost units unrelated to operator names. |
| `search/MacroCompilationContext.kt` | Sample-specific compression compares unary functions on **all positions**, for all possible target valuations of every sampled shape. It keeps endpoint states and nonemptiness. U looks beyond the initial position, so root-only agreement would be unsafe. |
| `search/SmallFormulaBound.kt` | Enumerate a legal two-node `U(p,p)` even though its truth equals p. A required root operator can distinguish the two. |
| `MacroAssignmentDecoder.kt`, `dag/`, `FinalSolutionVerifier.kt` | Rebuild both port heads before forming the binary node. Numbered labels preserve identity and the renderer prints `U(left,right)`. Check the task alphabet, structure, profiles, cost, sample labels and every stored anchor and edge bit. The concrete evaluator scans the loop and then the entire trace backwards. |
| `baselines/atlas/`, `baselines/atlas_b/` | Keep the upstream learner intact. Its explicit U formula already has an eventual-right guard. The matched variant restricts X and U successors to the current trace, handles a singleton ordering, and checks that the task alphabet equals the alphabet counted against b. Compare only the matched explicit DAG solver with MacroATLAS. |
| `baselines/oracle/rq1_exact_smt.py` | Include U in arity, operator validation, counting, extraction and concrete checks. Replace the implicit implication default with explicit operator cases. Acyclic SMT expressions enumerate right witnesses from the loop entry at the last successor. The independent concrete witness checker iterates from false. |
| `scripts/run_experiments.py` | The original suite uses the original SHA-256 from the paired manifest and shares B, b and the translation scope. The historical suite, statistics and plotting paths keep their U-free meaning. Each replay requires a fresh directory outside datasets and results. |

## Scope of exactness

The preservation result assumes sufficient skeleton and fiber coverage and
closure under representative replacement. The hard constraints must be
expressible by the implemented states and identity or connectivity tests.
Any shared U costs one binary node. Replacing a private unary path preserves
the empty flag, so each retained old parent-child pair scores once, even
if it occurs on both ports. The lexicographic objective first maximizes that
score and then minimizes the reachable DAG size.

The optional Robot declarations exposed a separate boundary case. A reserved
identity outside the rooted DAG cannot consume B. The slot bound reserves
room for such inactive names. A reached unique literal always uses its
declared identity. The exact enumerator and SMT oracle allow missing optional
identities. The SMT runner tries lower retention levels only after all sizes
at the higher level are proved infeasible. Unknown and timeout remain
inconclusive.

The independent SMT parser accepts the frozen profiles and a restricted
named-node grammar (numbered declarations, a named root, direct child facts,
root membership, and optional scored pairs). Both parsers fail closed outside
their respective supported fragments. The unrestricted reference ATLAS keeps
its original scope and solver behavior. It is never a fallback in these checks.

## Reproduction and observed results

The checks used Ubuntu 26.04 under WSL2 on x86-64, OpenJDK 21, Maven 3.9.9,
Kotlin 1.7.0, AlloyMax 1.0.3, SAT4JMax and the bundled Open-WBO, Python 3.14
and Z3 4.14.1. Run from the repository root with the pinned Python solver.

```sh
sh scripts/build.sh
python3 -m unittest discover -s baselines/oracle -p 'test_*.py' -v
python3 scripts/check_until.py
```

| Check | Observations |
| --- | --- |
| JVM suite | 121 tests, zero failures, errors or skips. The existing 243 tiny tasks, 50 repair tasks and 80 matched comparisons still pass. |
| Python suite | 13 tests passed, including 125 historical plain cases, the original and adapted manifest checks and the profile regressions. |
| Three-way JVM comparisons | 63 tasks in `StrongUntilTest` with the same inputs, B, b and objectives. All 23 SAT and 40 UNSAT cases agreed with exhaustive ordered DAG enumeration. Every SAT objective agreed. The 36 seeded cases use 21267. |
| Four-way comparison | 12 cases, 7 SAT and 5 UNSAT, zero mismatches. A common file feeds Z3, exhaustive enumeration, ATLAS-B and native MacroATLAS. The tests overlap the JVM suite. |
| Ordered semantics | All 228 two-proposition lassos through length three, every loop entry. With the formula pinned, the SMT disjunction asserting any incorrect bit was UNSAT. A nested, shared DAG with compressed unary words was also checked on all 1,252 lassos through length four. |

The four-way cases include an objective tradeoff. With one scored pair
`Until0->x0` and b=1, the optimum at B=4 is (0,4). At B=5 it is (1,5).
A smaller formula cannot displace a solution with a higher retention score.

### Paired replay

```sh
for suite in original benchmark; do
  for kind in solving oracle translation; do
    python3 scripts/run_experiments.py --suite "$suite" --kind "$kind" \
      --task 5to10Traces/0154.trace --output "runs/0154-$suite-$kind"
  done
done
for task in voting_machine/voting14.trace peterson/base/liveness5.trace; do
  for kind in solving oracle; do
    python3 scripts/run_experiments.py --suite original --kind "$kind" \
      --task "$task" --oracle-query-seconds 45 --output "runs/$task-$kind"
  done
done
```

| Suite and task | B | b | ATLAS-B | MacroATLAS | Z3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| original, 5to10Traces/0154.trace | 6 | 2 | 3 | 3 | 3 |
| benchmark, 5to10Traces/0154.trace | 6 | 2 | 5 | 5 | 5 |
| original, voting_machine/voting14.trace | 13 | 2 | 4 | 4 | 4 |
| original, peterson/base/liveness5.trace | 18 | 2 | 5 | 5 | 5 |

These are verified SAT optimum sizes. For the first row both learners
recovered `U(x0,x1)` and the SMT oracle proved sizes 1 and 2 infeasible.
Both translation-only runs for each alphabet stopped before solving.
The CLI and the bounded-cost solver also returned this formula in MACRO mode.

```sh
cp="target/classes:lib/AlloyMax-1.0.3.jar:$(cat target/runtime-classpath.txt)"
java -Djava.library.path=./lib -cp "$cp" cmu.s3d.ltl.app.CLIKt \
  --macro force --macro-max-nodes 6 --macro-max-binary 2 -s OpenWBOWeighted \
  -f datasets/original/5to10Traces/0154.trace --macro-debug runs/force
java -Djava.library.path=./lib -cp "$cp" cmu.s3d.ltl.experiment.ExperimentMain \
  --mode macro --cost-strategy bounded --file datasets/original/5to10Traces/0154.trace \
  --B 6 --b 2 --output runs/bounded
```

All 623 original tasks were parsed with their own operator alphabets and
matched bounds. The 525 that allow U comprise 485 plain, 30 Peterson and 10
Voting tasks. The 20 Robot and 78 Weakening tasks omit it. This validation
did not rerun the entire 623-case solving or translation campaigns. Historical
timings, solved counts and PAR-2 apply only to the original U-free study.
