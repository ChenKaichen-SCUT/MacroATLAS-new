# R5 graph language and implementation index

The syntax reference is [ATLAS, Fig. 5 and Section IV](https://eskang.github.io/assets/papers/icse25-atlas.pdf). The implemented grammar and free-variable rules are in [language.md](language.md). The fixed graph, activation and score judgements are in [semantics.md](semantics.md). Table entries below show the input spelling. The graph carrier is V. Relation types Rj denote subsets of V to the jth power. Prop is Boolean and Int is a signed source comparison value. Unwrapped scores have a separate type.

[implementation.tsv](implementation.tsv) gives the 65 rule-specific source and verification functions, consumers, test identifiers and exact responses to uncertainty. The first 64 obligations date from S2. EQUALITY was added in the EQ review. Join by rule to [obligations.tsv](obligations.tsv) for dependencies and countermodels, then by proof to [P01–P14](../../theory/round5/extensions.tex). [dependencies.md](dependencies.md) records the T01–T14 transition. The code entry format is path#function@line in the frozen source. [checked-paths.json](checked-paths.json) records its digests.

## Grammar coverage

A number in the pair column identifies `paired-NN` under `release/pairs` in the joint evidence. Both graphs use the same samples and ordered port structure. The first is FFx0, the second GFx0. Each named condition accepts the first and rejects the second. See `release/fixed.json` for the actual structures and component values. The final column names additional generated controls, including negative inputs that must stop before a solver. A counterexample to a compound observation can occur in the enclosing test, even where one operand is constant.

| Fig. 5 family | User spelling | AST and judgement | Compilation | Pair | Other controls |
|---|---|---|---|---|---|
| Program, clause, definition | `fact {p[root]}`, `pred p[v:DAGNode]{v in F}` | facts, defs, call, Prop | expand in global environment with evaluated arguments | 32 | defs, outside-0, bad-13 |
| Function definition | `fun f[n:DAGNode]:set DAGNode {n.*l}` | defs, R1 to R1 | sort and dependency check, inline on application | 32 | S15, bad-13 |
| Boolean negation, conjunction | `not (root in G)`, `root in F && some root.l` | not and and, Prop | complement, conjunction, also adjacent members | 01,02 | ast-00–02, bad-14 |
| Disjunction and implication | `root in F or no F`, `some F => no G` | or, implies, Prop | disjoin or guard, preserve empty antecedent | 03,05 | ast-09, bad-23 |
| Equivalence, conditional | `root in F iff some F`, `some F => root in F else no F` | iff, if, equal branch sorts | two-way implication or bitwise selection | 04,06 | ast-25, bad-15 |
| Universal and existential | `all x:F \| ...`, `some x:F \| ...` | qall, qsome, Prop | extend lexical environment, quantify legal bindings | 10,11 | S13,S14, bad-02 |
| Declaration and grouped variables | `all x:F,y:x.l \| ...` | groups, dependent R1 | product restricted by each preceding assignment | 13 | ast-03–05, bad-12 |
| Tuple variable | `some a,b:DAGNode \| a->b in l and ...` | two groups or one grouped declaration | guard by tuple membership, implication for all, conjunction for some | 08,19 | ast-43, bad-08 |
| Additional multiplicities | `no G`, `one x:F \| x=root`, `lone x:DAGNode \| some G` | no, qone, qlone, Prop | count satisfying extended assignments | 07,09,12 | ast-14–15, bad-19 |
| Membership and inclusion | `root in F`, `F in DAGNode` | in, like arity to Prop | per-tuple implication, singleton for membership | 00,13 | K1, bad-05 |
| Equality | `G = none`, `root = F` | =, matching sorts | equivalence per tuple, special multiplicity demand on labels | 14 | equality, neq, eq-outside, bad-22 |
| Cardinality and all five comparisons | `#F >= 2` and alternatives | # to Int and numeric comparison to Prop | reduce at four bits then use signed order | 24–29 | ast-22–24, bad-21 |
| Constants, variables, empty set | `x0`, `root`, `F`, `none`, `x` | id, declaration position, Rj | fixed rows or lexical relation | 00,10,14 | raw-varroot, raw-varx0, bad-01 |
| Set union and difference | `root in F+G-G` | + and -, Rj | merge tuple keys, compute membership once | 15 | ast-29–31, bad-07 |
| Intersection | `some F & root` | &, Rj | conjunction at equal tuple | 16 | S16, bad-08 |
| Cartesian product | `some (F->F) & l` | arrow, Ra times Rb to R(a+b) | concatenate tuple coordinates | 23 | ports, bad-24 |
| Join | `root.l` | dot, Ra times Rb to R(a+b−2) | disjunction over the shared column | 02,10 | S07, bad-10 |
| Positive and reflexive closure | `root.^(l+r)`, `root.*l` | ^ and *, R2 | intermediate-object recurrence with active diagonal for star | 20,21 | S15, bad-06 |
| Converse | `x0.~l.~l` | ~, R2 | transpose pairs | 22 | ast-21, bad-05 |
| Domain and range restrictions | `F <: l :> F` | <: and :>, Rj | test first and last coordinate | 17 | S16, bad-09 |
| Comprehension | `{x:F \| x in root}` and tuples | set, Rj | one bit for each satisfying assignment | 18,19 | ast-17–18, bad-11 |
| Call | `ok[root]` | call, declared sorts | formal bindings only | 32 | S15, defs, outside-0 |
| Nonempty set objectives | `minsome (root & F)`, `maxsome (root & F)` | signed occurrences | guarded disjunction and active tuple count | 30,31 | M0,M1, bad-16, bad-27 |

The vertical bars within inline expressions are the quantifier and comprehension separators. Named identities, all four optimisation forms, JSON ordered ports, default ranking, mixed signs, activation, choice of domain and exact edge costs are extensions beyond the Fig. 5 formula productions. Check `multi-owner`, `ports`, `optional-zero`, `rank-a` through `rank-d`, `hier`, `signed`, `ast-10`, `ast-11` and `ast-32` through `ast-37`. The 29 directed cases include all required release scope and syntax controls. The release cross-check uses raw input bytes and every numbered candidate graph, including those whose final sample classification fails.

## Physical entry points and execution boundaries

* JVM CLI.kt, ExperimentMain.kt and ExtensionMain.kt call ReleaseEntry.dispatch before a historical parser or default bound can run. The direct oracle entry is baselines/oracle/extensions.py. Versioned invocations converge at scripts/solve_extensions.py. Historical invocations retain the earlier implementation. The five entry pairs M0 and M1 and one direct trace are separate processes. See release/entries.
* In method/release, frontend.split and Parser compile original UTF-8 through exactly one token stream. Types.visit resolves occurrences and prevents unsupported terms from reaching grounding. domain.allocate and bound emit the hierarchy and proof premises. There is no syntax-template shortcut in this path. GlobalBody, ResponseHoles, NNF, CNF, DNF, propositional restrictions and fixed weakening are literal graph expressions. L4 retains its finite observers and 134-rule adapter index in ../round4/implementation.csv.
* relations.Program resolves tuple membership, hard activation and score occurrences. encoding.construct selects one representation. blocks.tile and protect are the private-block algorithm. baselines/atlas_b/released.py explicit uses individual topological objects. baselines/oracle/release_smt.py adjacency and equations use unrestricted order and temporal recurrences. domain.tiny iterates ordered graphs. All use the versioned typed source and shared structural relations. The independent parser, interpreter and graph pool in scripts/audit5/source.py have no such dependencies.
* The Boolean compilation gates.py uses the required source arithmetic only for numeric predicates. Its threshold counters and lock arithmetic operate at natural list sizes. ReleaseSolver.java consumes one unmodified decision file per actual call. The SMT adapter pushes a complete fresh assertion list onto a checked empty frame. A surviving session keeps no problem assertions. The catalog is scoped to one fixed request and keyed on the entire source, request, allocation, observer plan, alphabet through the source, shape set, flags, normalizer and encoding version. No semantic memo table crosses requests.
* The versioned source certificate entry is scripts/verify_source_certificate.py. scripts/audit5/certificate.py checks each occurrence of a decision, including feasibility, candidate improvement, inheritance and all returned graphs. model.py reconstructs the canonical circuit using the trusted schema and independently serialises it. legacy.py plus LegacySchema.kt reconstruct historical decision templates in the built checkout. The detached L4 parser reports its reduced attribution level. Whole-file replay and independent source enumeration are recorded separately.
