[Closure forward obligations and countermodels](closure-map.tsv) and [data flow](dataflow.md) supplement this earlier index. The closure reverse function index and specialization audit are regenerated for the frozen source under artifacts/closure.

# From proof to executable events

The authoritative forward ledger is [mapping.tsv](mapping.tsv). Its 26 entries point to [P1–P12](../../theory/single/derivation.md), decisive conditions, the audit procedure, positive inputs and separating counterexamples. The [module-qualified reverse ledger](reverse.tsv) enumerates production and audit functions, calls, branch lines and file hashes, keyed to those 26 entries. Source line numbers are for the frozen candidate. The [raw inventory](../../artifacts/bounds/validation/reverse.tsv) comes from tests/single/index.py after building. research/bounds/index.py disambiguates names such as the two normalize functions and checks the final references. A mapping states what to check. The arguments establishing the implications are in the derivation.

| Inference | Producer | Submitted evidence | Independent checks | Positive and boundary examples |
|---|---|---|---|---|
| R01 | normalize, World.add | R01 expanded typed conjuncts, source spans, binder table, aliases | roots, replay | owner, helperbind, soft |
| R02 | setup, saturate | R02 local representative, exist, absent | intervals, Context.prove | one, missing, inclusion |
| R03 | saturate, allowed | arity, exist, absent | dom, prove | swap, propagate, missing |
| R04 | saturate | merge, ancestor, apart | prove, same, apart | repeated, loop, alias |
| R05 | normalize, saturate | reach, ancestor | reduce_term, prove | two, three, hidden |
| R06 | activate, contains, entails | R06 domain, actual tuple, lexical substitution | check_trigger, member, guard | local, guard, shadow2, cycle |
| R07 | branch | R07 split, separate premise chains, meet of surviving arms | replay.branch | either, arm, emptyarm |
| R08 | setup, saturate | ports with universal instance or endpoint evidence | separated, prove | path, double, helper, strict, filter, share |
| R09 | count_bounds, refine, conclude | R09-R10 ranges, witnessClasses, labels, M D E | intervals, finish | choose, signed, cost, residue tests |
| R10 | conclude | R09-R10 or all arms refuted | finish, replay | labels, loop, no, zero, raised |

Each proof step denotes the **whole preceding sequent plus its conclusion**. The predecessor edge supplies the complete context. Zero in sourceSpan points to the source table at node 0. There, triples contain the fact token, byte/character/UTF-16 span and owner. The ordered conclusion lists normalized typed bodies. Bound references use their declaration token. An R06 node carries the instantiated body source and binder substitution. A case guard pairs the split node and arm index. A meet forgets local symbols and retains shared external judgements and componentwise minima. Unproved residual syntax always remains in the full circuit. The verifier checks the submitted prefix, including the actual clique, before advancing. It cannot add a missing membership or alternate witness.

P1–P7 are independent of SAT4J. P8 is about all source-bit assignments. P9 distinguishes its mathematical assumption vector from the operational solver contract. P10–P12 require verified positive graphs and exact negative answers. In a run with no negative decision, a matching floor and checked witness suffice, independently of a negative oracle. The external checker shares the base grounding and primitive gate constructors. Small-domain source enumeration and direct gate truth tables separately test that interface.
