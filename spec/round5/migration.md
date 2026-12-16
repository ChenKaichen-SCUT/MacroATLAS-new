# Semantics migration ledger

Run joint-05. Each request is preserved in the frozen13 or extra directory of kit. Columns give the original frozen L4 reference reader, all observed ATLAS requests in chronological order (request/effective and SAT status, * after the native CLI stopping point), final release result, one complete attainer's global and reached vertex and edge counts, and the independently enumerated score at each reachable binary ceiling starting at zero. A dash means no prior observation or no witness. U denotes an infeasible prefix. The lexical error has no domain. The symbol U in this table has no temporal meaning.

| Input | Prior L4 | Native requests | Final | V,A,E,EA | Prefix scores |
|---|---|---|---|---|---|
| B0 | [3] | 3/4 SAT | [2] | 4,3,2,2 | [2] · [2] · [2] · [2] |
| B1 | [3] | 3/3 UNSAT | UNSAT | – | U · U · U |
| B2 | [3] | 3/3 UNSAT 4/4 SAT | [2] | 4,3,2,2 | [2] · [2] · [2] · [2] |
| E0 | [1] | 1/1 UNSAT | UNSAT | – | U |
| E1 | [1] | 2/2 SAT | [1] | 2,1,1,0 | [1] · [1] |
| G0 | REJECT shape () | 3/3 UNSAT 5/5 SAT | [4] | 5,5,4,4 | U · [4] · [4] · [4] · [4] |
| G1 | [5] | 3/3 UNSAT 5/5 SAT | [4] | 5,5,4,4 | U · [4] · [4] · [4] · [4] |
| K0 | [2] | 3/- ErrorSyntax | INVALID_INPUT | – | – |
| K1 | [2] | 3/3 SAT | [1] | 3,2,1,1 | [1] · [1] · [1] |
| M0 | [0,2] | 3/3 UNSAT | UNSAT | – | U · U · U |
| M1 | [1,2] | 3/3 SAT | [1,1] | 3,2,1,1 | [1,1] · [1,1] · [1,1] |
| R0 | [2,4] | 3/5 SAT 4/5 SAT* | [2,4] | 5,4,4,3 | U · [2,4] · [2,4] · [2,4] · [2,4] |
| R1 | [2,4] | 3/5 SAT 5/5 SAT* | [2,4] | 5,4,4,3 | U · [2,4] · [2,4] · [2,4] · [2,4] |
| S01 | – | 3/3 SAT | [1] | 2,2,1,1 | [1] · [1] · [1] |
| S02 | – | 3/3 SAT | [2] | 3,3,2,2 | [2] · [2] · [2] |
| S03 | – | 3/3 SAT | [2] | 3,3,2,2 | [2] · [2] · [2] |
| S04 | – | 3/3 SAT 4/4 SAT* | [3,3] | 4,4,3,3 | [3,3] · [3,3] · [3,3] · [3,3] |
| S05 | – | 3/3 SAT | [2,2] | 3,3,2,2 | [2,2] · [2,2] · [2,2] |
| S06 | – | 3/3 SAT | [2] | 3,3,2,2 | [2] · [2] · [2] |
| S07 | – | 3/3 UNSAT 4/4 SAT | [3] | 4,3,3,2 | [3] · [3] · [3] · [3] |
| S08 | – | 2/2 SAT | [1] | 2,2,1,1 | U · [1] |
| S09 | – | 3/3 SAT | [2] | 3,3,2,2 | U · [2] · [2] |
| S10 | – | 3/3 UNSAT 4/4 SAT | [4] | 4,4,4,4 | U · [4] · [4] · [4] |
| S11 | – | 3/3 UNSAT | UNSAT | – | U · U · U |
| S12 | – | 3/3 SAT | [2] | 3,2,2,1 | [2] · [2] · [2] |
| S13 | – | 2/2 SAT | [1] | 2,2,1,1 | [1] · [1] |
| S14 | – | 2/2 UNSAT | UNSAT | – | U · U |
| S15 | – | 3/3 SAT | [2] | 3,3,2,2 | [2] · [2] · [2] |
| S16 | – | 3/3 SAT | [2] | 3,3,2,2 | [2] · [2] · [2] |

## Explicit compatibility operations

An unmarked schema-1 envelope remains L4. Its historical last size level and zero-hit adapter are logged. Four engines separately repeated M0 and M1 in L4 with [0,2] and [1,2]. Hard G0 with root equality now proves the G head, yielding [5] in L4. K0 now fails lexical admission in both languages. See migration and migration-replay. The old source observations are unchanged. No identities are erased to achieve the release costs.

Q01–Q16, X01–X06, P, T, G, Z, GB, RH and MIX keep the earlier L4 expectations without rewriting any baseline. The four complete external manifests are under previous/legacy/{v1,r2,new} and previous/r4/run. previous/certificates/refutations.json checks the pre-fix P1, P6, T19, T20, GB1–3, RH1–2 and MIX snapshots. The updated source ledger and detached ledger agree on all verified decisions. Their attribution labels distinguish availability of trusted model templates.

The separate atlas-paper-cost experiment allows E0 and E1 to achieve [0]. The first-sat policy on S04 gives [2,2]. Neither switch changes the final-scope release rows. The native short-word successor, zero-length cost and repeated soft occurrences have explicit diagnostics in the [counterexample notes](../../docs/round5-counterexamples.md).
