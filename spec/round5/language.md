# R5.1 • Source language

A judgement is parameterised by semantics, scope policy and operation. Unmarked schema 1 means `l4`, with the contract in ../round4/language.md and ../round4/semantics.md and the corrections below. `atlas-release` and `atlas-paper-cost` share the following contract. No inference from path names, expected strings or reference files. Source bytes are immutable. Conditions on user inputs apply before dead-code elimination.

## Bytes and sorts

An envelope is one UTF-8 JSON object with unique keys throughout, no NaNs, surrogate code points or trailing values. Schema is integer 1, trace a relative or absolute string, B a positive integer. Optional and objectives use the legacy shapes, subject to the rules below. Release B must agree with the nominal field. A direct trace synthesises the envelope with that B. CLI switches select mode and never rewrite bytes. No Boolean is an integer. The annotation field is inert except in the separate expected operation.

Split at the first five literal --- occurrences. Require at least four fields, pad missing fifth and sixth with empty strings. Parse each of the first two fields by nonblank lines in order as positive, then negative. At least one sample. A line contains one or more comma-separated bit vectors separated by semicolons, optionally followed by :: and a decimal loop index optionally annotated by a final bracketed string on that line. Empty suffix or omitted index denotes 0. Trim surrounding ASCII whitespace on fields, bits and index. If h is the number of positions, require 0 ≤ j ≤ h. For j=h repeat the last position forever. The first state determines n. Validate every bit, then right-pad missing columns with zero and project to the first n. Field three is a duplicate-free comma list from !, F, G, X, &, |, ->, U and prop. The first eight enable Neg, F, G, X, And, Or, Imply and Until. prop is a marker only. Field four is [q] or d, both decimal naturals. In the latter case q=2^d−1. Avoid materialising giant powers before capacity checks. Normalisation v1 replaces a repeated loop by its primitive period and moves its start back one state at a time while the preceding state equals the last, rotating the period accordingly. The unshortened word is retained for checking. Record raw ATLAS behaviour separately, including JDK toInt failures, extra separators and invalid singleton next syntax.

Read field six in UTF-8. Positions count half-open original bytes, Unicode scalars and UTF-16 units. Retain token order and all tokens' intervals, including occurrences later deemed redundant. R5 uses absolute trace coordinates. L4 retains its recorded program-relative secondary coordinates. Whitespace is ASCII HT through CR or space. Skip // and -- to line end, and /* through the first */. A comment separates tokens. Use maximal matches for identifiers, decimal strings and punctuation. Variable names have the pattern [A-Za-z_][A-Za-z_0-9']*. Reserve the frozen Alloy lexer words

~~~
abstract all and assert as but check disjoint disj else enum exactly exhaustive exh
expect extends soft fact for fun iden iff implies Int int in let lone module none
not no softno one open or partition part pred private run seq set sig some
maxsome minsome String sum this univ
~~~

and R5 Boolean constants true and false. A declaration cannot redefine a graph constant, AP, signature, relation, helper, reserved word or other declaration. Use the numbered AP constants x0 through x(n−1). Unknown operators, disabled labels and non-canonical AP references fail before search. A binder can shadow a constant (including root, x0, F0), outer binder or local of another scope. Each occurrence resolves to the nearest earlier declaration in its lexical scope, identified by the declaring token index. A grouped list cannot declare a spelling twice. A domain sees previous groups, never its own group. A function body sees its own formals and globals, never the caller's locals. Signature facts see this, with unqualified ports on that singleton interpreted as this.l or this.r. All top-level signatures and function names are visible throughout the module. Reject cycles in the call graph as unsupported. Do not infer scope from line breaks.

## Grammar

The alternatives below are metalanguage. A comma-separated list is nonempty unless marked optional. Multiple declarations with one domain abbreviate one binder per listed name. Groups are separated by commas. The group with disj ranges over pairwise different choices. A tuple domain may equivalently be written as independent node declarations restricted by a tuple membership guard as described below.

~~~
program    ::= item*
item       ::= "one" "sig" names "extends" signature "{" "}" [block]
             | ["soft" rank] "fact" [id] block
             | "fun" id "[" [groups] "]" ":" type "{" expr "}"
             | "pred" id "[" [groups] "]" block
groups     ::= group ("," group)*
group      ::= ["disj"] names ":" ["one" | "set"] expr
names      ::= id ("," id)*
rank       ::= ["[" nat "]"]
type       ::= ["one" | "set"] signature ("->" signature)*
block      ::= "{" expr+ "}"
expr       ::= id | nat | "none" | "iden" | "true" | "false"
             | "(" expr ")" | block | expr infix expr
             | expr implies expr "else" expr
             | prefix expr | id "[" [expr ("," expr)*] "]"
             | quant groups ("|" expr | block)
             | "{" groups "|" expr "}"
quant      ::= all | some | no | one | lone
prefix     ::= ! | not | no | some | one | lone | # | ~ | ^ | *
             | maxsome rank | minsome rank | softno rank
infix      ::= or || iff <=> implies => and && in not-in = != < <= =< > >=
             | + - & -> <: :> .
~~~

Read `not in` and `!in` as the same comparison. From low to high, bind quantifier bodies, or, iff, implies including else, and, not, comparisons and multiplicities, union/difference, #, intersection, product, domain restriction, range restriction, join/application and converse/closures. Else attaches to the closest open implication. Implication and product associate right, other infixes left. A bar continues through all explicit connectives at its level. Adjacent formulas begin a new conjunct only within a block. An identifier list followed by a colon distinguishes quantification from multiplicity and comprehension from block. Function calls have explicit brackets. A relation application can be expressed by a join. A tuple (a,b) in R in Fig. 5 means a,b:DAGNode with a->b in R guarding a universal by implication and an existential or comprehension by conjunction, similarly at larger arity. This is capture-avoiding surface notation, with the latter spelling as the input protocol. No second-order set quantification. Parameter and result annotations constrain relation type. In accordance with inlined function use, they introduce no hidden multiplicity facts. The built-in helpers childrenOf/desc, childrenAndSelfOf/subNodes, ancestorsOf, ancestorsAndSelfOf and subDAG accept sets of nodes. Use n.l and n.r for l(n) and r(n).

Sorts are Boolean, signed source integer and node relations of positive arity. All graph subclasses share the carrier V. Empty none is unary by default, polymorphic in a matching relational context. Write none->none for a binary empty literal without context. A product is concatenation, a join contracts one column from each side with positive remaining arity. Set and equality tests use matching sorts. Order is on integers. A quantifier ranges over one node per variable. A comprehension returns tuples of its variables. Function calls match arity and sorts. Infix implies with else requires Boolean guard and equal branch sorts. Declarations introduce disjoint singletons below enabled operators. A further single child of a singleton is an alias for the same element, subject to sibling disjointness. Two such children make the domain empty. Other Alloy modules, external or recursive functions, additional fields, arbitrary signature declarations, bit arithmetic outside cardinality comparisons and trajectory queries fall outside this interface.

A set objective is permitted as a fact conjunct under grouping, hard implication/conditional branches and universals. Its activation is the conjunction of enclosing domain membership and branch guards. Guards are ordinary formulas. Reusable soft conditions are ordinary formulas in a soft fact. Use a computed set, including a comprehension, for a quantified score. Arbitrary soft annotations beneath negation, a choice of existential witness or in a function body have no unique occurrence activation and are outside the objective language. This restriction does not limit nesting in the pure Fig. 5 formula or the relational argument of a score.

## Compatibility

All prior templates remain expressed by their source conjuncts. Root and primitive count tests, parent, no reuse, disjoint AP, NNF, both exclusion tests, Body, Holes, both weakening forms and repair have no mandatory co-occurrence in release. Missing paths are empty sets. L4 retains the earlier admission tests, including hard reach. Correct the lexical blacklist and permit independently established G from the hard singleton root identity as evidence for the complete response shape. Do not turn declarations, optional names, an unanchored inference cycle or a guarded test into such evidence. Retain L4's narrower dependent binding discipline. Whitespace in indices is parsed once after trimming. See the migration ledger for earlier rejections.
