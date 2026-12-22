# Contract for one bounded learner

[Closure semantics and evidence states](closure.md) are normative.

This document fixes the source problem independently of any representation. The only public operation consumes a request path, a new output path and a positive millisecond budget (default 120000). It seeks an attained optimum at the final scope. Old calls including explicit semantic selectors require checkout 07f98be2ce07f9ed824b96cc094b0a60418c76d9. No other objective, scope, solver or search option can be supplied.

## Transport and typing

Use the following release fragment with the lexical rules and precedence of the bound graph language in [the release reference](../round5/language.md) and the iterative negation correction. This is a description of the accepted subset, not arbitrary Alloy.

~~~text
file       ::= trace | envelope
trace      ::= positives --- negatives --- operators --- budget [ --- ignored [ --- program ] ]
row        ::= bitvector (; bitvector)* [ :: loop [annotation] ]
operators  ::= op (, op)*                    op ::= prop | ! | X | F | G | & | | | -> | U
budget     ::= natural | [natural]
program    ::= declaration*
declaration ::= one sig names extends name {} [block]
              | [soft [rank]] fact [name] block
              | pred name [parameters] block | fun name [parameters] : result block
block      ::= { expression+ }
expression ::= reference | numeral | call | (expression) | block
              | prefix expression | expression infix expression
              | expression implies expression else expression
              | quantifier declarations ( | expression | block )
              | { declarations | expression } | score [rank] expression
score      ::= minsome | maxsome | softno
quantifier ::= all | some | no | lone | one
~~~

Use UTF-8. Split at most five delimiters. Require a nonempty sample family, one bit per declared AP in the first state, right padding or truncation thereafter, loop index from zero through length inclusive, endpoint mapped to last, absent index zero. The ignored field has no influence. The distinct operator tokens map to the original labels, prop adds no operator. Keep comments and original span conventions. A raw d gives q=2^d−1, [q] gives q directly, s=n+q. A schema-1 JSON envelope requires trace path and matching positive integer B=s and permits only optional (a name-to-type object) and objectives (a nonempty list) beyond those three fields. Duplicate keys, incompatible endpoint roles, mismatched budget, mode declarations, malformed syntax and bad types are invalid. Natural header and priority scalars retain the 4096 significant decimal digit resource guard and raw depth the 4096 limit. Exhausted implementation resources give no decision.

Names are lexical. A block conjoins adjacent expressions. Bind tighter in the order or, iff, implies, and, Boolean negation, comparisons, union/difference, cardinality, intersection, product, left restriction, right restriction, join, transpose or closure. Implication and product associate right. Keep the existing spelling aliases. Boolean prefixes require Boolean operands including comparisons, so true = !G is invalid. Multiplicity and set objectives consume set operands. Relation sorts have positive arity. Pairwise set tests require matching arities, product adds them, join removes two with a positive result, restrictions require a unary domain and at least two columns, closure and transpose use binary operands. The empty relation none adapts to the contextual positive arity subject to these minima. Integer comparisons use signed four-bit values, # counts modulo sixteen. Quantifier variables range over individual elements, disjoint groups select distinct values. Comprehensions collect the ordered tuples of the declared variables. Definitions are acyclic, type checked before use and capture free. Implicit this in signature facts qualifies unqualified fields. Unknown names, cycles in inheritance, collisions and ill-typed declarations fail. Unsupported modules, recursive definitions, higher-order binders and nondeterministic scoring contexts are outside the accepted fragment. The admission boundary is the frozen release reader, including its invalid versus unsupported partition.

## Graph and objective

Let c count distinct mandatory bases after resolving singleton extension. Top-level bases and present optional identities inject into operators of their prescribed types. A singleton child is an alias, two sibling singletons of one singleton conflict. The original allocation is made once at s. There are n fixed APs, B_s=max(s,n+c) total capacity and C=B_s−n operator capacity. Each enabled label cap is at least its mandatory count and otherwise s, or max(0,s−n) for the sole label. No enabled operators permits only the APs.

Ω consists of all such finite ordered acyclic graphs and bindings, including unreachable components. Each non-AP has exactly its operator arity. The root is one existing vertex. V contains every vertex, A is the reflexive forward closure of the root, M=|V|−n, K counts binary parents in A, D counts all distinct-child binary parents. E=l∪r is the global set of ordered pairs. Interpret sets, identity, composition, closure, products, restrictions, comprehensions and quantifiers over actual objects only. subDAG restricts E by reachable parents. Set equality with a label tests its whole extension. Comparisons with none respect arity.

Over the infinite repetition defined by a row, classify its initial position. X follows the wrapping successor, F and G quantify over the inclusive future. At t, p U q requires some finite j≥t with q at j and p throughout [t,j). Boolean connectives act pointwise. Require every hard fact, sample label and activated nonempty objective. Call this feasible set S.

A ranked soft conjunct contributes its truth indicator. In deterministic scoring positions (hard conjunction, universal binder, implication consequent or selected conditional arm), active maxsome and minsome require a nonempty set and contribute plus and minus its cardinality. softno contributes the negative cardinality without a guard. A source occurrence can contribute once per active binding. Register even inactive occurrences and keep owner identity. Implicit priority zero adds −|E| and requires |E|>0. JSON retain-pairs counts distinct reachable pairs, retain-ports counts distinct reachable triples including role C,L,R after alias resolution, min-size counts V negatively, max-count and min-count score a named operator globally. Missing handles cannot score. The j-th zero-based JSON entry of N has identifier N−j, registered ascending after the default, with priority h+N−j above largest previous h. Aggregate signed integers by priority. Maximize g in decreasing rank order. Negate a coordinate on display only if every occurrence there is negative. Algorithmic counts have no wrap.

## Inference and prefix contract

Let S be the feasible set above. U counts unary parents, B2 binary parents, L reachable literals. A judgement is valid for **every** full graph and binding satisfying the hard hypotheses, its guard and its region. Existential names are fresh local choices in an extension of that binding. Only universal consequences after forgetting these choices may escape. A proof is an ordered DAG of individual judgements or batches (a complete abstract state may be one judgement). Each records id, rule, sourceSpan (source token anchors), bindingIds, scope, region, guard, earlier premises, conclusion and witnessClasses. Link uses by proof root and region. Store unsupported deductions and truncations. Keep every original constraint in the decision problem.

| Rule | Required premises and consequence | Failure boundary |
|---|---|---|
| R01 | Typed hard top-level conjuncts, positive conjunction, expanded nonrecursive calls by lexical binder, owner facts instantiated at the actual singleton | Ignore soft terms, comments, expected answer, sample hints and unproved activations |
| R02 | Fixed AP, root, base or live singleton, some/one or positive natural lower implies existence. Intersect with at-most-one for uniqueness. Equality is two inclusions | Mere inclusion permits empty. Named, optional and set-valued labels differ |
| R03 | On actual objects refine possible labels by intersection, including unions of compatible labels. Every label requiring a port makes it singleton, none permitting it makes it empty. An existing path needs all prefixes | Record conditional restrictions without manufacturing targets at a mixed arity or absent prefix |
| R04 | Merge equal singleton endpoints, aliases, identical ports of equal parents and members of an at-most-one set. Distinguish incompatible labels, injected identities, strict ancestors, disj and explicit disequality of live singletons | Reclose after merging. No unique names assumption for paths or binders |
| R05 | Seed root and explicitly included live points, propagate reachability through proved paths and equality. Recognize reflexive children via either union order or the exact helper | Strict descent excludes the starting point. Global presence alone says nothing about reachability |
| R06 | Instantiate all on tuples independently known to belong to domains, respecting disj. Entailed antecedents activate implications. Required positive some/one bind fresh witnesses per occurrence and environment | An empty or unknown domain, cyclic premise or shadowed name never proves a guard |
| R07 | Split necessary disjunctions and conditionals into covering alternatives. Keep common facts on common objects, minimum numerical lower and maximum upper. Remove only independently refuted branches | Weaken an undecided arm to true if necessary. Never join arm-local witnesses |
| R08 | For an actual binary parent use unequal children, incompatible endpoints, empty port intersection here or globally, or disjoint reflexive subtrees filtered by a set covering every terminal | A strict closure or partial AP filter alone is insufficient. A local proof stays local |
| R09 | Count cliques of distinct members after alias closure. Use disjoint label sums and max on overlaps, intersect natural intervals with actual capacities and signed4 residues | Ignore unresolved composite comparisons. No signed wrap in costs or bounds |
| R10 | Contradictions include incompatible live labels, collapsed disequalities, forced cycles, positive and empty, impossible cardinalities or original allocation | Work limits and a small physical prefix cannot prove global infeasibility |

Use finite paths, finite binder work and monotone rounds with conservative cutoff. Write W for verified clique sizes, N for other certified minima, H for sums of per-label minima by arity. Unproved additions are zero. Take

~~~text
L* = max(1,W_L,N_L)                  D* = max(0,W_D,N_D,L*-1)
U* = max(W_U,N_U,H_U)                B* = max(W_B,N_B,H_B,D*)
M* = max(1,c,W_M,N_M,U*+B*)          E* = max(1,M*+D*,N_E)
~~~

Global separation also permits D* at least B*. N_E concerns only the whole edge union. For M>=h take max(E*,max(M*,h)+D*). For each rank sum positive upper bounds per activation, subtract proven negative magnitudes (otherwise zero), subtract this edge floor once at rank zero. Unknown positive means infinity. Use h=max(k+1, local requirement), with local requirement 0 globally, previous m+1 in the difference and current m+1 outside. The last closed empty prefix k starts at M*−1. Compare in decreasing rank order until the first strict comparison or unknown. Equality throughout permits stopping. See [paper examples](study/README.md).

Only R_m = S intersect M<=m is materialized, width n+m, fixed original allocation. Global contradiction closes the problem. Otherwise certify the skipped interval [0,M*-1] and start at M*. Decision on the first prefix asks feasibility. After EMPTY ask only M>old. After OPTIMAL ask M>old and strict lex improvement. A negative proves emptiness in the first two cases, verified inheritance in the third. On any positive optimize the **whole** current prefix. At each level start from achieved gain, clamp the upper bound by the whole-prefix ceiling and actual positive bit capacity. Reject violations. Lock on equality with evidence. Otherwise ask the upper midpoint, advance to actual gain on success or decrease to threshold minus one. Never add a confirmation call. Only reuse certified answers of identical meaning in this prefix (including monotone negative thresholds under identical locks or an actual satisfying witness). End on full coverage, proved empty exterior or no possible strict improvement over an attained optimum. Otherwise advance by one.

## Session and evidence

One SAT4J instance per materialized prefix. Bind request and trace bytes, schema, allocation, layout, step, base definitions, source mapping, facts and levels. Use strictly sequenced, length-delimited or line-framed messages with matching response, session, step, m, call, base and previous append digest, variable range, clause count and payload digest. ASK binds the whole ordered query, cursor and assumptions. Reject extras. BEGIN registers and loads all definitions then permanent units once. APPEND adds only new consecutive total definitions, no empty batches. END discards all state. A contradiction on loading a genuine clause requires an indexed conflict and full payload. Faults invalidate the session.

Constant 1 has one positive unit, inputs have no clause. For AND(v,L) emit (-v,l) in order then (v,-L). For IFF(v,a,b) emit (-v,-a,b),(-v,a,-b),(v,a,b),(v,-a,-b). All arguments signed, no variable zero. Cache GE(i,t)=at_least(bits_i,shift_i+t) with multiplicities, EQ=GE(t) and not GE(t+1). After(k) counts live bits >=k+1. Better is a disjunction of equal prefixes and a strictly greater next coordinate. Supply only current assumptions, respectively [], [After], [After,Better], [EQ for each higher lock, GE for this threshold]. Save concatenable segments and the exact cursor. Validate complete unique input coverage, all definitions, facts and assumptions before recovery. Independently check the full graph and goals.

Distinguish logical, discharged, reused, dispatched, returned, decisive and verified events. Charge the one absolute deadline from reading through cleanup. Preserve the stage, elapsed costs and partial evidence on failure. TIMEOUT, UNKNOWN, CAPACITY, BACKEND_ERROR and CHECK_FAILED have no formal graph, value or certificate. Replay from external bytes under the original budget. Negative decisions are conditional on the trusted solver unless independently exhausted. Shared grounding remains in the trust boundary. A positive graph plus a matching structural ceiling needs no negative decision.
