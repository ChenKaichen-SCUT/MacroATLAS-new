# MacroATLAS implementation

The implementation is Kotlin. Paths below are relative to
`src/main/kotlin/cmu/s3d/ltl/`. Public package names are inherited from the upstream
code and remain unchanged so that moving files does not change behavior.

## Reading order

| Step | Source | Role |
| :--- | :--- | :--- |
| Parse inputs | `samples2ltl/TaskParser.kt` | Parse labeled lasso traces, operator alphabet, bounds, and custom constraints |
| Recognize the supported domain | `macro/search/RecognizedConstraintAnalyzer.kt` | Construct the constraint plan, protected identities, budgets, and objective |
| Classify unary words | `macro/unary/UnaryNormalizer.kt` | Compute the behavior class of a word over !, X, F, G |
| Preserve constraint state | `macro/constraint/` | Constraint automata and their product states |
| Construct fibers | `macro/fiber/FiberTable.kt` | Bounded breadth-first enumeration with shortest representatives |
| Build the macro representation | `macro/kernel/` | Anchors, ports, contraction, canonicalization, and expansion |
| Compile the backend | `macro/search/MacroAlloyModelBuilder.kt` | Macro constraints, lasso semantics, size accounting, and repair objective |
| Optimize | `macro/search/MacroLearner.kt` | Invoke AlloyMax and decode the optimized assignment |
| Validate | `macro/search/FinalSolutionVerifier.kt` | Check the expanded DAG, constraints, budgets, traces, and objective |
| Run an experiment | `experiment/ExperimentMain.kt` | One task per JVM, with explicit method selection and structured output |

## Representation invariants

The fiber key records the input constraint state, behavior class, whether the
word is nonempty, and output constraint state. In particular, the empty word is
distinguished from a nonempty word with the same behavior. Acceptance is checked
at the consumer; intermediate nonaccepting states are not silently discarded.

Protected identities and sharing boundaries stay explicit in the skeleton.
Repair first maximizes retained direct edges and then minimizes expanded DAG
size. The final concrete verifier checks the expanded output, not only the
compressed representation. These invariants are documented in source comments
and exercised by the tests under `src/test/kotlin/`.

With p required identities the implementation allocates at most
`min(B, p + 3b + 2)` anchor slots. Each optional identity may reserve
an inactive slot outside B. Only reachable nodes contribute to cost.

## Until and structural constraints

The parser maps the task symbol `U` to the Alloy signature `Until`.
The analyzer derives both alphabets from the task. A numbered declaration
such as `Until0 extends Until` retains its identity separately from its
operator. Named left and right facts select distinct ordered ports. Raw
constraints outside the recognized grammar are rejected by forced search.

The ATLAS NNF fact permits valid Until subtrees and requires the child of
Neg to be a literal. Propositional, CNF, DNF and the Boolean positions in
the fixed G and response templates exclude temporal nodes. The Peterson
outer shape alone permits temporal arguments. Weakening restricts all
strict descendants of its implication to Boolean syntax. No profile adds
an operator absent from the input.

The generated Until equation uses the trace-local successor and reflexive
future relations, with both child values taken after their selected unary
words. The concrete verifier scans the loop then the whole trace backwards.
It checks every anchor and port bit as well as the reconstructed formula.
See [the proof](../theory/strong-until.pdf) and [validation](../VALIDATION.md).

## Commands

Run `sh scripts/build.sh` from the artifact root. The root Maven module compiles
this source tree together with the two baseline trees and runs the Kotlin tests.
Use `python3 scripts/run_experiments.py --help` for the portable experiment runner.
Shared parser/backend interfaces remain here to avoid divergent copies across
the two methods.
