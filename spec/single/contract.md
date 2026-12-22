# Contract for one bounded learner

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

## Obligations fixed before comparison

1. Preserve binding, scope, graph, reachability and occurrence identity. Prove K≤M≤C and e=M+D. In overlap one mandatory Until fills both the mandatory and binary requirements. c+low is only an initial inclusive capacity suggestion. A necessary lower bound is max(c,Umin+low).
2. Prove local encoding both ways for every prefix and every lock, threshold and difference. Prove the singleton-layout inverse independently of any quotient. A retained wider candidate must also preserve every observation under simultaneous substitutions, including protected G and root=F.
3. Compare the chain S∩{M≤m} with the nested rectangles S∩{M≤m,K≤b}. In the former use M>m0 alone, in the latter the disjunction of both crossings. Include m=0. The initial m is min(C,max(1,c+low)) if there are operators and zero otherwise. Step one. No solution with fewer objects is discarded.
4. Prove local signed bisection, strict lexicographic improvement, fresh optimization after improvement, inheritance only from a verified attained optimum and exact absence of improvement. No-decision outcomes give no bound.
5. Prove global score ceilings independently of local bits, exterior coverage and finite progress under either schedule. Only one schedule and representation may survive the preregistered comparison. A successful result is UNSAT or OPTIMAL with the complete original final domain and an actual attaining graph. Ties need not be enumerated.
6. Externally bind original bytes, budget, limits and ordered evidence. Check clocks, costs, malformed frames, failures and cleanup. Distinguish exhaustive source truth, checking positive witnesses, shared grounding and trusted negative decisions. No incomplete result is a proof.
