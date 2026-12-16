# Trace conversion check

The synthetic two-state model in [two.aut](two.aut) has a positive cycle 0,1,0 on send/ack and confirm/ready. Its negative cycle uses retry/ready at state 1. The event predicate x0 designates the confirm input. Both runs are legal for the automaton. Their labels come from F x0.

The [RERS 2019 industrial training page](https://www.rers-challenge.org/2019/index.php?page=industrialTrainingPhase) links the [LTL training archive](https://www.rers-challenge.org/2019/problems/industrial/rers_19_industrial_ltl_training_Mar_13th.zip). Its SHA-256 is `9cbc1c7559093103c01258d271944a9e38209107cf6105f38c781a3addaa7992`. The retained [m217.aut](m217.aut) is the literal entry `rers_19_industrial_ltl_training/data-structures/m217/m217_LTL_CTL.aut`, SHA-256 `e729649d19b6e6118c81b5881804132b70abbad3e6f642016577fd12f5c3aba0`. Its header declares 2,226 transitions and 14 states. Only 32 transitions are explicitly listed. We use only those lines and infer no missing transitions.

Under the [industrial problem definition](https://rers-challenge.org/2019/index.php?page=problemDescI) encode each step at two consecutive times, first its input then its output. Start at 0. The selected property is eventual occurrence of input usr1_ai2_re5. It is a deliberately separating property. Acceptance of a log by a component would not supply a property label.

| Class | States | Transition line indices from zero | Alternating labels in order | Loop position |
|---|---|---|---|---:|
| Positive | 0,1,3,0 | 0,1,3 | ai1_ce1 · usr1_ai2_ce2 · usr1_ai2_re5 · usr1_ai4_ce2 · usr1_ai4_re3 · ai1_VoidReply | 0 |
| Negative | 0,1,0 | 0,2 | ai1_ce1 · usr1_ai2_ce2 · usr1_ai2_re6 · ai1_VoidReply | 0 |

The measured run carries the complete role-tagged alphabet, one-hot indices and the AP projection in `release/inputs/events-m217.events`. Its companion trace requires an F root with child x0 and uses the implicit release cost. The synthetic run has analogous files. scripts/audit5/events.py checks the source of each transition, the return edge and the labels. Both tests go through the same four engines and an independently enumerated truth table.

For two distinct AP vertices the translation of weak Until is `(a U b) or G a`. Either there is a first occurrence of b preceded only by a, or a holds forever. Release is `not ((not a) U (not b))`, since violating release means discovering a failure of b before any prior a. Each original two-operand operator has three vertices and two edges. With shared atoms, weak Until expands to five vertices and five distinct pairs, release to six vertices and five pairs. ../recheck/independent.py compares these DAGs with descending greatest-fixed-point iterations of `b or (a and Xz)` and `b and (a or Xz)` respectively. Starting with true, step d checks the next d positions before the stopping condition. The first repeated valuation position closes the finite orbit, so h steps suffice. The test includes all input pairs, loop starts and positions for lengths one through five. This is an adapter and rewrite check only.
