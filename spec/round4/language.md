# L4 input contract, revision 1

This document and semantics.md define membership and truth before compilation. Alternatives in the grammar use “/”. Adjacent quoted punctuation denotes separate tokens unless listed as one lexeme. Schema 1 is unchanged.

## Envelope and text

Read one UTF-8 JSON object with unique keys at every level, no trailing value, exactly schema (integer 1), trace (string path relative to the envelope unless absolute), B (integer in 1..2147483647), and optionally optional and objectives. A Boolean is a separate sort. Integer bounds used in the input representation must fit. Arithmetic below uses mathematical integers. A backend capacity or time failure cannot justify a decision.

Split UTF-8 trace bytes at the first five ASCII --- separators. Four fields are compulsory. Missing fifth or sixth fields denote the empty annotation or program. Fields one and two contain respectively positive and negative samples, one per nonblank line. Overall at least one is required. A line is a nonempty semicolon list of nonempty comma lists of bits 0 or 1 followed optionally by :: and the loop start (default 0, including an empty suffix). A trailing bracketed annotation on that index has no meaning. The first state of the first available sample determines n. Normalize every later row to n by setting missing bits false and dropping columns outside the alphabet. Thus all mathematical valuations have arity n. The decimal index j of an infinite lasso is less than its number h of positions. Preserve the historical finite-trace syntax j=h as a separate input adapter, equivalent to the nonempty singleton last-state loop at h-1. Reject any larger index or empty trace. Field three is a duplicate-free comma list drawn from !, X, F, G, &, |, ->, U and legacy prop. These enable Neg, X, F, G, And, Or, Imply, Until respectively, with prop a marker only. The first four operators are unary. The last four are ordered binary. AP names are the canonical decimal spellings x0 through x(n-1). Field four [q] means B=n+q. Bare depth d means B=n+2^d-1. The fifth field carries no obligations. Field six is the program. Whitespace around fields and bit entries is immaterial. Direct trace entry infers B, programmatic entry supplies the same tuple explicitly. An explicit budget override constructs a new instance with the stated bound.

Preserve bytes, including CRLF. Offsets are half-open and zero-based. Record original byte interval and token interval for every occurrence, counting from the trace start and the first program token respectively. Secondary coordinates count Unicode scalar values and UTF-16 units from the first character after trimming outer whitespace in the program. A scalar of code point c contributes len(UTF8(c)) bytes and 1+[c>65535] UTF-16 units. Whitespace includes space and ASCII controls HT through CR. Scan left to right, skipping whitespace, // and -- to LF or end and /* through the next */ (no nesting). A comment separates tokens. Longest matches are ASCII identifiers [A-Za-z_][A-Za-z_0-9]*, decimal naturals [0-9]+, ->, &&, <=, >=, and single punctuation. No numeric rounding. Bindings use case-sensitive spelling. The trace separator rule applies before comment handling.

## Syntax and sorting

~~~
Program     ::= (Decl / Fact)*
Decl        ::= "one sig" Name "extends" Op "{}" [ Link ]
Link        ::= "{ l = Imply0 }"            (G0 only)
Fact        ::= "fact {" Expr+ "}"
Expr        ::= Primary (("and" / "&&") Primary)*
Primary     ::= "(" Expr ")" / Closed / Hard / Dep / Legacy / Quant
Quant       ::= "all" Var ":" Domain "|" Expr
Domain      ::= "DAGNode" / "Literal" / "DAGNode - Literal" / Op
              / "root.*(l+r)" / Body / Holes
Body        ::= "childrenAndSelfOf[root.l]"
Holes       ::= "childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]"
Closed      ::= "root in" Op / "#(" Op "& childrenAndSelfOf[root])" Cmp Nat
Cmp         ::= "=" / "<" / ">" / "<=" / ">="
Hard        ::= "root =" Ref / Ref "in childrenAndSelfOf[root]"
              / Ref "in root.*(l+r)" / Ref "in childrenOf[" Name "]"
              / Name "." ("l"/"r") "=" Ref / "no l & r"
              / "root.l in Imply" / "root.l.r in F"
Dep         ::= "lone" v ".~(l+r)"                         [DAGNode or DAGNode - Literal]
              / "(" v ".l.*(l+r) &" v ".r.*(l+r) & Literal) = none" [root.*(l+r)]
              / v ".l in Literal"                          [Neg]
              / v "in (Literal + Neg + And + Or + Imply)" [DAGNode or Body or Holes]
              / v "in (Literal + Neg + And + Or)"         [DAGNode]
              / "no childrenOf[" v "] & And"              [Or]
              / "no childrenOf[" v "] & Or"               [And]
Legacy      ::= Repair / WeakBody / Left / Right / RightAnd / Edges
Repair      ::= "maxsome[2] subDAG[root] & (" Pair ("+" Pair)* ")"
Pair        ::= Name "->" Ref
WeakBody    ::= "all" w ": Imply {"
                "all" a ": childrenOf[" w "] |" a "in (Literal + And + Or + Neg)"
                "all" b ": childrenOf[" w "] & Neg |" b ".l in Literal"
                "all" c ": childrenAndSelfOf[" w ".l] & Or | no childrenOf[" c "] & And"
                "all" d ": childrenAndSelfOf[" w ".r] & And | no childrenOf[" d "] & Or }"
Left        ::= "Imply0.l = x0 or (Imply0.l in And and Imply0.l.l = x0)"
Right       ::= "Imply0.r = x1 or (Imply0.r in Or and Imply0.r.l = x1)"
RightAnd    ::= "Imply0.r = And0 or (Imply0.r in Or and Imply0.r.l = And0)"
Edges       ::= "(And0->x1 + And0->x2) in subDAG[Imply0.r]"
~~~

Op is an enabled label, Name an Op concatenated with nonempty digits of the same declared sort. Ref is an AP or a declared name. Numbered names are distinct by spelling. Declarations have program scope and must be unique. Hard references exclude optional names. Direct syntax uses l for a unary child and L, R are spelled l, r for binary children. Every label in a predicate or profile must be enabled, including labels in a vacuous body. Every AP constant must be in range.

A binder is an identifier fresh for its enclosing environment and distinct from signatures, paths, relation names, constants and reserved syntax in use. Variables a,b,c,d in WeakBody range in separate scopes, each different from w. Shadowing in a dependent nested rule or capture is outside the fragment. Disjoint scopes may reuse names. Each variable occurrence resolves to its enclosing binder, identified by its token position. Dep is available only under the indicated domain with v the bound spelling. Within Quant only grouped conjunctions of Closed and matching Dep are allowed. No free occurrence of v is allowed in Closed. Hard and Legacy are outside binders. Consume the longest explicit conjunction after a bar at the same grouping depth. Adjacency starts another formula only at block level. Parentheses around a quantifier end its scope. Fixed disjunctions have priority over a direct equality prefix and require parentheses as a whole when explicitly conjoined. No rule separates by line. Preserve every duplicate and its grouping.

## Complete-program side conditions

* A Boolean alphabet predicate or the Or/And exclusions require the alphabet, Neg child predicate and at least one exclusion. Both exclusions may coexist. NNF and the larger propositional alphabet also stand alone.
* Body and Holes each admit any nonempty grouped conjunction of their Dep and Closed, including repetitions of just one kind. The two path subset atoms form a pair. Require this pair together with an explicit Holes quantifier or an independently guaranteed G root. No pair is required for Holes itself. A conditional root inside a possibly empty binder alone never licenses the old incomplete template. Unconditional tests include top-level conjuncts and tests over the three universally inhabited domains. A complete G or response profile abbreviates the conjunction of the actual source facts. It contributes no additional predicate.
* Any weakening fragment requires Link, root = G0, declared G0 and Imply0, WeakBody, Left, and exactly one alternative, Right or both RightAnd and Edges with declared And0. Repeated identical hard components have the same meaning. Additional facts are still conjoined.
* Repair occurs at most once. Its distinct pairs specify the first optimization level. The two Robot adaptations in semantics.md apply before assigning hard and soft sorts. Each remaining hard operator must be in the least set seeded by root identity and reflexive reach facts and closed from source to target of direct or strict descent requirements, including Link and the forced And0 descendant. This is a syntactic admission check. A cyclic list of names without a seed fails it.
* JSON optional maps distinct fresh numbered names to enabled operator labels. JSON objectives excludes Repair. It is a nonempty array of exact records {kind:min-size}, {kind:min-count or max-count,op:Op}, {kind:retain-pairs,items:[[Name,Ref],...]}, or {kind:retain-ports,items:[[Name,role,Ref],...]}. Values other than arrays are strings here. Sources and targets can also be optional. Each role is C for unary or L or R for binary. Empty lists and duplicates are legal. Two different targets at the same source and role within a level are invalid. Require exactly one min-size as the last level. If absent, objectives default to the legacy repair level if any, followed by min-size.

Malformed envelopes, duplicate keys or declarations, incomplete delimiters, missing conjuncts, unclosed comments, malformed counts, unknown or disabled references, untyped roles, invalid samples, budgets or objective conflicts are INVALID_INPUT. Well-formed out-of-fragment relations, unlicensed dependence or capture, general disjunction, incomplete supported profiles and missing hard reach proofs are UNSUPPORTED. Neither permits dispatch. Errors precede simplification. In particular support for a conditional test is independent of whether activation is provable. JSON and direct modes preserve the same logical fragment. Fallback has no role in this specification.
