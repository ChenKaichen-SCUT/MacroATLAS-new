# S2 typed translation calculus

## Representation and judgment

A context Γ fixes the byte pair, normalized signature, identity sorts and adapter. Write [Γ,s] f for “every typed graph and binding satisfying the source and scope s satisfies f”. Scopes are entire instance, B-restricted, prefix and temporary query (prefix, lock, probe). Reuse goes only from a larger domain to a contained one. Use B scope for every forward step when thresholds have been clipped. No prefix fact enters that closure.

An occurrence is a path in an ordered forest of declarations, blocks, groups, conjunctions, binders and atoms with exact spans. Occurrence identity includes the instance, block, token interval and role. A binder origin is the quantifier occurrence. Objective occurrences retain their JSON array indices and the legacy original pairs. Alias-free source links survive duplicate merging. Parse completely, validate references including inactive ones, decide exact adapters, sort names, validate reach and roles, then decompose. A rule summary may point to several leaves only when their complete multiset, side conditions and conjunction are accounted for. Normalize AP and operator endpoints, child roles and natural thresholds. Never normalize by matching a substring.

The raw IR J0 consists of the validated signature, hard/optional partition, occurrence forest, typed atoms, structural subprogram and ordered objectives. For each binder preserve every dependent predicate as a universal, every closed occurrence as an obligation (origin, binder, original domain, nonempty test, closed predicate, raw natural and bounded comparison). A top-level closed fact has true guard. The three axiomatically inhabited domains admit true guard by BASE. All other guards use operator presence, label presence, left or holes activity. Retain original obligations even on constant folding. Interpret each raw atom as in semantics.md. Pure dependent rules assert no existence. Path subsets remain two empty-safe tests. Preserve every conjunction even if the executable plan shares a profile predicate. Grouping operations have the following exact licenses.

* CNF and DNF are conjunctions of the alphabet, NNF and corresponding exclusion on the matching domain. Share the alphabet and NNF, preserve additional conjuncts. Never infer an Or or And.
* A G or response abbreviation consumes only the independent facts actually in the conjunction. The general execution uses separate path predicates and subtrees even when a complete template matches. A template selected in a compatibility route must have the entire independent outer shape.
* Weakening joins Link, bound four-rule body, named root, Left, and the matched right alternative. Retain actual identity and edge predicates. A derived descendant from Imply0 to And0 follows from equality to the right child or its left child. Robot adapts the sorts before propagation, based only on independent matching facts in language.md. Do not bootstrap an adapter via reach of a name it might demote.
* Retention items deduplicate only as complete tuples within a level. The last coordinate is always size. Hard graph tests, truth on samples and vector evaluation have separate outputs.

## Finite proof system

Let A(S) mean inhabited, N(t) reachable named object, E(p) defined path, T(p,o) defined with that type, and C(i) the necessary closed test of occurrence i. Use paths ε,L,LL,LR,LRL. Repeated source citations of a conclusion admit canonical first evidence. Every step records its rule, source occurrences, conclusion, scope and earlier proof IDs. The following are inference schemata with all premises conjunctive.

| Id | Premises | Conclusion |
|---|---|---|
| BASE | finite typed nonempty rooted graph | E(ε), A(All), A(Literal), A(RootClosure) |
| SOURCE | unquantified closed atom i | C(i) |
| SEED | hard root equality or reflexive reach of t | N(t) |
| EDGE | N(s), hard direct or strict descent s to t | N(t) |
| ROOT | C(i) a root label or hard root identity with type o | T(ε,o) |
| EXIST | T(p,o), or N(t) with hard operator type o, or C(i) count of o with lower bound ≥1 | A(o) |
| LEFT | A(o) for an operator, T(ε,o) for an operator, A(NonLiteral), or E(L) | A(NonLiteral), E(L), A(GlobalBody) |
| PATH | T(p,o) with required child h, ph in the finite path list | E(ph) |
| TYPE | E(p) and an independent subset p in o | T(p,o) |
| HOLES | E(LL) or T(L,o) for an operator | A(ResponseHoles) |
| LIFT | A(S) and original universally closed occurrence i over S | C(i) |
| FALSE | source guard implies a comparison false throughout [0,B] | exclude the guard |
| CONFLICT | necessary intervals disjoint, or necessary guard and exclusion in the same domain | empty domain |

Multi-conclusion rows are separate steps. LEFT can be factored through E(L), HOLES through PATH. It suffices to use the independent direction(s) generating each consequence. A hard name can serve as a seed of existence only after its reach derivation succeeds. A label alone never types a particular endpoint. A raw implication can be cited without its consequent. A necessary root or count can enter bounds only with C(i). Optional declarations, scores, solver slots and post-query witnesses supply no premises. FALSE can be implemented by retaining an implication to false. CONFLICT may conservatively use only arithmetic. No need to infer every contradiction.

Initialize the fact map empty. Generate axioms and source seeds, then only consequences whose premises were in a frozen previous map. Insert missing conclusions once, using deterministic witness order for simultaneous proofs. Stop at equality. Use one proof root per conclusion and keep every original source, including duplicate obligations. The checked optimized IR J adds only derived facts and certified bounded consequences to J0. Necessary facts can guide the search while model generation keeps J0. Source permutations preserve truth and the least set of semantic consequences up to occurrence renaming, even when witness IDs change.

Example. Three distinct facts A(F)⇒#X≥1, A(X)⇒#G≥1, A(G)⇒#F≥1 produce no positive label evidence alone. Adding root in F first enables A(F), then the first and second counts and finally the third. A proof of G existence still cannot supply a G root.

## Representation invariants and consumers

* Concrete and explicit decisions use the actual roots, ordered ports and transitive closures. SMT uses only active indices with arity guards. Tiny generates child-first objects and all compatible partial injections. Partial graph pruning requires a monotone violation or an upper bound on every completion. Never decide a root-dependent atom on a temporary last vertex.
* Macro uses independent finite bottom-up predicates in a product. For a missing child take a=d=0 and all universal checks true. For a node define a by L presence, d=a(L), P by local propositional membership and both P children, Bp=P(L), Jp=P(L)∧Bp(R), Hp=Jp(L). For subsets remember Imply/F labels, right absent-or-F and its value at L, and left absent-or-Imply. Use the dependency closure of requested coordinates. The output color contains acceptance and all externally read bits. Refine over both ordered binary contexts with reachable siblings. Allocate state IDs by registry and read root activity after the virtual word. Preserve per-port input and output states through both quotients.
* Global keys contain state pair, normalized temporal function, nonempty bit, needed head and saturated private counts. Label guards require at least one, live comparisons require min(B,n+1), count goals B. Take maxima per label. Replace only temporal action by exact shape functions in layer two. Choose shortest then lexical. Tag distinct real carrier units, never sum overlapping subgraphs. Keep all bound identities, APs, binary nodes and shared unary nodes as anchors. A nonempty chain owns its own intermediate vertices.
* Bounded normalization replaces n>B by B+1 and evaluates constant tests before bit-vector emission. From each necessary count intersect [0,B] with [n,n], [0,n−1], [0,n], [n+1,B] or [n,B]. Clip lower bounds at B+1. Take max with hard distinct name count and necessary root indicators per label. L=max(1,number of distinct required APs). U and D sum unary and binary lower bounds respectively. Use kMin=max(D,L−1), kMax=min(K0,B−L−U,sum of binary uppers). Log every input and intermediate intersection including contradictions.
* A decision asks feasibility at B,k≤b with prior exact locks and a monotone next test. No lower or equality lock on size in quotient queries. DELTA at b after b−1 asks k>b−1 and a strict lexicographic improvement. A positive answer seeds optimization of the entire prefix. A negative answer inherits only a certified preceding optimum. Catalogs are immutable and request specific. SMT stack frames isolate locks and bounds. Stop after coverage or at earlier-coordinate extrema with size ≤L+U+b+1 (classic uses b+2). Any undecided obligation prevents certification.

## S4 refinement after the first encoding trial

HEIGHT uses full registry reachability by tree height. For the decision model intersect the catalog with h(input) + length ≤ cost scope. In each operand position emit transitions for all outputs of the retained fibers. The full state numbering, full transition table, observation algebra, two quotients and proof of representative dominance are unchanged. T10 proves that no legal expansion requires an omitted row. A verifier recomputes the height frontier from the full table and checks all applicable model equations.
