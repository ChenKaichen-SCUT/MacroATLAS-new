# Denotation of L4

Fix a well-typed envelope. A candidate is a finite nonempty DAG H=(V,r,λ,L,R), a binding η and, locally, a lexical environment ρ. Every object is reachable from r. λ ranges over AP and enabled symbols. An AP has no successors and at most one object per label. An operator has L and has R exactly for a binary label. Two ports may agree. Equality of operator labels and even of all successors does not identify objects. Unnamed operators are legal. E is the set union of port graphs. For set Y write cl(Y)=Y.E*, desc(Y)=Y.E+. Paths apply partial images left to right. The empty image remains empty under every path and closure. Node constants abbreviate singletons. Count m=|V| and k=number of binary objects.

## Interpretation of names

Use one typed partial injection η from operator names to V. Hard names must have values. AP references resolve by label and may be absent. Any absent hard endpoint makes that atom false, including an AP required by a weakening relation. Names in objectives alone do not require an object. ρ is extended for the lexical body only. A bound variable denotes an actual node, independent of η.

The historical Robot adapter recognizes the following exact sets of distinct legacy pairs.

* RA has And0→G0, G0→Neg0, Neg0→x2, And0→F0, F0→x0.
* RR has And0→F0, F0→x0, And0→F1, F1→x1.

Require declared sources, an independent unconditional And root test, the nonliteral single-parent rule and distinct ports. RR also requires the Neg child rule. Only then classify precisely the sources of these pairs as optional. Explicit JSON optionals are additional. The remaining declarations retain hard singleton meaning. Native singleton signatures alone would force every declaration. This adaptation models the old repair interface, so a missing source is possible and gives zero. Extra pairs disable the exception. Further hard conjuncts remain mandatory. A guarded And root without independent evidence is insufficient.

## Structure

Evaluate facts and conjunctions by intersection, grouping by identity, and all v:S | A by the conjunction of A at ρ[v↦u] for every u in S. Empty conjunction is true. Domains denote V, the AP nodes, their complement, a label preimage, cl(r), or the sets below. Closed atoms do not consult ρ. Contradictory active facts have no satisfying binding.

* ROOT_LABEL(o) tests λ(r)=o. ROOT(t) tests r=t. REACH(t) tests t in cl(r). BELOW(s,t) tests t in desc(s). DIRECT(s,h,t) tests the actual indicated successor of s equals t.
* DISTINCT tests L(v)≠R(v) at each binary object. NO_REUSE and NO_REUSE_OP bound |{u:(u,v)∈E}| by one for each v in V or just for operator v respectively. DISJOINT_AP requires cl(L(v)) and cl(R(v)) have disjoint sets of AP labels at every reachable v.
* COUNT(o,cmp,n) compares |{v∈V:λ(v)=o}| with the arbitrary natural n by the indicated relation. The object set remains V inside a quantifier.
* NNF requires every Neg child to be an AP. Until remains permitted. Let P be AP plus Neg,And,Or,Imply and Q=P minus Imply. PROP requires every reachable label in P. CNF requires Q everywhere, NNF and no And strict descendant of any Or. DNF exchanges And and Or in the last condition.
* Define Gset=cl(r.L), Rset=cl(r.L.L) ∪ cl(r.L.R.L). The corresponding Prop predicates test P at every member. Their activity flags aG,aR mean nonemptiness. The path subset tests require every member of r.L labelled Imply and every member of r.L.R labelled F, respectively. Both hold on missing paths. GLOBAL_PROP is a G root with Prop on Gset. OUTER is a G root with both subsets. RESPONSE adds Prop on Rset to OUTER. The individual components can apply separately as specified in language.md. Each Closed conjunct C under S holds exactly when S is empty or C holds. A body with only closed tests adds no Prop or NNF.
* WEAK_A and WEAK_C require r=G0, L(r)=i=Imply0. For every implication w, (1) all strict descendants are in Q, (2) Neg strict descendants have an AP child, (3) for each Or in cl(L(w)) no And occurs strictly below it, (4) for each And in cl(R(w)) no Or occurs strictly below it. Let a=L(i), b=R(i). Require a=x0 or (λ(a)=And and L(a)=x0). Require b=t or (λ(b)=Or and L(b)=t). For A take t=x1. For C take t=And0 and require both distinct directed edges (t,x1),(t,x2) of E restricted to cl(b). The port order here is free. This is a statement about the bound t even if another copy has the same children.

## Traces, goals and domain

A lasso of length h with loop j denotes the infinite word with position map π(t)=t for t<h and j+((t-j) mod (h-j)) otherwise. At infinite time t interpret an AP from its column at π(t), Neg by complement, And by intersection, Or by union and Imply by complement of left or right. X shifts to t+1. F and G quantify existentially and universally over times ≥t. Until(a,b) requires some s≥t satisfying b and a at every u with t≤u<s. This includes s=t. Samples require root truth at 0 for positives and falsity there for negatives. Keep this test separate from structure.

For each level deduplicate the complete items in that level. A pair scores its indicator of E membership, even when two ports realize the edge. A port scores the indicated C=L for unary, L or R for binary. An undefined endpoint scores zero. Retention maximizes the sum. A count level minimizes or maximizes the distinct-object count in V. The last level minimizes m. Compare vectors at the first differing coordinate using that coordinate's direction. Ties admit all minimizers. Score evaluation is independent of constraint truth.

Let D(B,b) contain exactly typed candidates satisfying structure and samples, m≤B and k≤b. With no binary alphabet K0=0, otherwise K0=B−1. Omitting b asks for D(B,K0). A supplied b is a prefix query (larger b may be clipped to K0). Only empty D warrants UNSAT.

## Hand calculations and migration

| Graph | aG | aR | explanation |
|---|---|---|---|
| x0 | 0 | 0 | no seed |
| F(x0) | 1 | 0 | L is an AP |
| F(F(x0)) | 1 | 1 | LL is the AP |
| U(x0,F(x0)) | 1 | 0 | R is irrelevant |
| U(F(x0),x0) | 1 | 1 | LL exists |
| X(Imply(x0,F(x0))) | 1 | 1 | both subsets hold without G |

GB1, GB2, GB3, RH1, RH2 and MIX accept x0 by empty universals and vacant subset tests. The two constant samples classify correctly so [1] is minimal. In OK1 an outer G root is independent, excluding x0. G(x0) meets both samples with cost two. A G root alone supplies L only. Adding the Imply subset types L, which supplies LL and LR, and the F subset then supplies LRL. In M01 the AP passes structure and fails the samples. In D07 the LL seed x0 passes while the LRL seed G(x0) violates Prop. Replacing that seed by Neg(x0) in D08 restores it. Duplicating a shared object changes object counts even when its truth agrees. The input change from earlier profiles is additive. Retain old rejections of incomplete pairs without an explicit holes domain or independent complete shape.
