# Release review and limits

The single implementation met the scoped engineering gates. It did **not** establish a uniform performance advantage. All seven T tasks and four of five H tasks were certified by the release. The comparator certified all twelve. On PL2 the release checked a cost-four graph after 17.169 seconds and then timed out on the last level test. The official result has no vector, witness, certificate or coverage claim.

## Traceability

The starting main branch and its remote agreed at [07f98be](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/07f98be2ce07f9ed824b96cc094b0a60418c76d9) without local edits. The baseline was a detached sparse worktree. Source and input bytes were compared to the supplied manifest before and after mechanism selection. One isolated branch of the experiment is reconstructed by patch only. The actual release was built on main.

| Gate | Status | Evidence |
|---|---|---|
| G0 | Met | [Preflight](artifacts/single/preflight/) contains baseline and kit checks, environment, exact plan, smoke runs, fixed resources and independent readout tests. The original pilot was compared offline only. |
| G1 | Met | 8450df2 fixed the source problem and decision rule. dab2b5d derived both possible schedules. 851073c independently compared projections including overlap, must-g and root-eq. All precede production changes. The control predicate was independently checked on 44 crossings before patching its encoder. |
| G2 | Met | [14 rows](artifacts/single/axis.json) chose one axis. [26 rows](artifacts/single/quotient.json) chose direct slots. All 70 old-tree fixed-predicate builds and 14 direct builds were offline. |
| G3 | Met | ddd219e bound proof replay. faa85c4 specialized the proof. [45ec3b2](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/45ec3b201d50b900ab5c108af44aed5b958f6169) froze the implementation. The clean [class and import inventory](artifacts/single/validation/index.txt) and [entry tests](artifacts/single/validation/entry.txt) cover all mains. |
| G4 | Met | [Forward map](spec/single/mapping.md), [reverse map](artifacts/single/validation/reverse.tsv), [previous lemmas](spec/single/lineage.md), [checks](artifacts/single/validation/) and [small evidence](artifacts/single/micro.zip) |
| G5 | Met with a holdout loss | [43 rows](artifacts/single/rows.jsonl), [original decisions](artifacts/single/raw.zip), [paired report](artifacts/single/pairs.csv) and [Robot](artifacts/single/robot.json). No additional 120 second learning runs. |
| G6 | Met | [Single article](paper/main.pdf), [proof](theory/single/proof.pdf), [frozen source](artifacts/single/production.sha256), [clean build](artifacts/single/validation/build.txt), [unpacked review](artifacts/single/validation/offline.txt), [reproduction](REPRODUCING.md). Delivery commit and remote identity are reported separately to avoid self-reference. |

The timing preregistration uses the phrase “ten alternating held-out pairs” in one sentence. The binding CSV and the executed plan are unambiguous. Five pairs comprise ten holdout calls. The three stages contain 14, 12 and 17 new calls respectively. The two recorded timeouts count against coverage.

## What changed

| Measure | Before | After |
|---|---:|---:|
| Public selectors besides paths, deadline and help | 16 | 0 |
| Independent within-scope expansion loops | 2 | 1 |
| Release engine choices | 4 | 1 |
| External transports | 2 | 1 |
| Current manuscript method narratives | historical main plus appended method | one |
| Directly maintained release Python, solve CLI, Java worker and main Kotlin files | 88 | 16 |
| Lines across exactly those files, including comments and blanks | 8,637 | 1,890 |

These code counts exclude validation, artifacts and baseline source in both trees. The expansion count excludes the old outer sequence of scopes, also removed. The old [path](spec/single/path.md) and the new [path](method/README.md) identify the transitions. Historical papers and their composition scripts remain snapshots. The release article is never assembled from them.

The removed code includes the old configuration and validation tree, fixed_scope, rectangles scheduling, unused optimism, scopes, tiny, two-axis advancement and the Y exclusion, binary gate and old interval predicate, analyze, normal, profile_action, action, catalog, tile, protect, regions, action_kind, closed_time, the SMT serializer and transport, comparison-engine dispatch and the old Kotlin learning and diagnostic mains. The historical algorithms are available at their original Git revision. Existing datasets, comparisons, regression sources and prior evidence have no changes. See [all 16 removed options](REPRODUCING.md). The active interpreter can no longer select a proof protocol by inspecting an option key.

## Validation and trust

The external truth table and second parser agree on every distinct projection in 16 tiny cases. They cover 45 prefixes, 65 rectangles, 120 rectangle transitions and 44 single-axis expansions. Direct circuit validation evaluates all 129,520 base valuations across the prefixes. The 153 satisfying assignments, counting a graph again at each eligible larger prefix, correspond exactly to the independently enumerated graphs with corresponding bindings and scores. It checks 379 actual predicates, including feasible and infeasible thresholds, negative values, activated occurrences and locks. The real CLI returned 14 optima and two infeasibility conclusions on the 16 tasks. Every such decision was checked against exhaustive source truth.

The migrated controls check 30,340 positions per tested temporal operation over all row lengths through five, 3,072 signed comparisons, 15,000 multiset threshold bits, 13 ordered registrations, conditional activation, scoped binders, ports and roots. The constrained 4097 sentinel uses two physical addresses, two port inputs and 32 estimated matrix bytes. The default thresholds remain 1,000,000 ports, 33,554,432 matrix bytes and 2,000,000 gates. No peak process-tree RSS measurement was taken.

Development logs in [development.zip](artifacts/single/validation/development.zip) include two rejected test-harness attempts. An over-early injection preceded input binding, and a reused test directory was correctly refused. Rewriting an unchanged envelope with a newline also masked downstream checks. The corrected controls preserve untouched bytes, reseal outer hashes and assert distinct rejection reasons. No reference, threshold, original measurement or input was changed to accommodate these fixes. A preliminary shell checksum command used a verification transcript as its input list. It was repeated with the supplied src.sha256 and compared with the transcript. The report reader now counts the terminal event kind because earlier failure rows also carry a status string. The unmodified event stream is authoritative.

All 20 single mutations and 16 failure controls are in the [clean audit log](artifacts/single/validation/guards.txt). This includes four deadline boundaries, UNKNOWN, capacity, decoder failure, malformed or repeated field ids, incomplete and extra frames, worker exit and missing evidence. All 136 selector and alias cases stopped before dispatch. Earlier test expectations for removed variants are documented in the lineage review. No historical matrix was run.

The ordinary proof grade is conditional-on-decisions. Positive graphs are interpreted on the original samples and checked for query membership. Model checking uses the shared finite grounding and independent serialization and evaluation. Backend negative answers must be correct. No general SAT refutation proof or independently attested timing is supplied. The larger study is outside the exhaustive domain. The supplied task-specific Robot reasoning independently checks both graph witnesses and the lower bound eight at full retention. The actual final prefixes end at six operators with a remaining edge floor eight. The independently checked vectors are [5,8] and [4,8] in retention/cost order.

## Actual paired results

Times are seconds. Each paired column is comparator K followed by direct F. The vector is the certified outcome on both sides except where explicitly split. First reports the one-based first checked SAT call for both and the direct verified time. No exact K verification timestamp is present. Proof is internal elapsed through successful closure. Wall includes Python launch and shutdown. Model size is cumulative dispatched Alloy bytes. Calls are returned / dispatched. Blank evidence is never assigned zero.

| Split | Task | Status and vector | First calls and F time | Proof | Wall | Bytes | Calls | F/K |
|---|---|---|---|---|---|---|---|---|
| T | RA | OPT [5, 8] | 2 / 2 at 1.024 | 2.208 / 1.733 | 2.369 / 1.918 | 380086 / 311013 | 6/6 vs 5/5 | 0.8095 |
| T | RR | OPT [4, 8] | 3 / 3 at 1.054 | 1.820 / 1.809 | 1.968 / 1.968 | 330144 / 321063 | 6/6 vs 6/6 | 0.9999 |
| T | PS | OPT [4] | 3 / 3 at 8.017 | 18.577 / 19.053 | 18.710 / 19.209 | 5103020 / 5106539 | 5/5 vs 5/5 | 1.0267 |
| T | PL | OPT [4] | 3 / 3 at 8.094 | 28.659 / 19.129 | 28.782 / 19.309 | 5133818 / 5111138 | 5/5 vs 5/5 | 0.6709 |
| T | V | OPT [3] | 2 / 2 at 1.231 | 1.856 / 1.667 | 2.018 / 1.818 | 373592 / 372144 | 3/3 vs 3/3 | 0.9005 |
| T | WA | OPT [5] | 3 / 2 at 0.945 | 2.700 / 1.616 | 2.820 / 1.818 | 626961 / 291014 | 7/7 vs 5/5 | 0.6446 |
| T | WC | OPT [7] | 4 / 2 at 1.258 | 6.312 / 3.098 | 6.428 / 3.271 | 1963132 / 879659 | 9/9 vs 6/6 | 0.5089 |
| H | RA2 | OPT [5, 8] | 2 / 2 at 1.065 | 2.094 / 1.768 | 2.219 / 1.968 | 384766 / 314878 | 6/6 vs 5/5 | 0.8867 |
| H | RR2 | OPT [4, 8] | 3 / 3 at 1.026 | 1.910 / 1.656 | 2.068 / 1.818 | 323948 / 314897 | 6/6 vs 6/6 | 0.8787 |
| H | PL2 | OPT [4] / TIMEOUT | 3 / 3 at 17.169 | 28.439 / NA | 28.580 / 30.185 | 6663352 / 6640712 | 5/5 vs 4/5 | NA |
| H | V2 | OPT [3] | 2 / 2 at 0.959 | 1.270 / 1.231 | 1.417 / 1.417 | 193657 / 192142 | 3/3 vs 3/3 | 1.0001 |
| H | WC2 | OPT [7] | 4 / 2 at 1.105 | 5.181 / 2.894 | 5.327 / 3.070 | 1523883 / 666306 | 9/9 vs 6/6 | 0.5764 |

T has 7 / 7 optima for each algorithm. H has 5 / 5 for K and 4 / 5 for F. H has one verified feasible-only result for F, none for K, and one unilateral completion for K. Across both sets there are no proven-negative study tasks, other failures, new F completions or joint timeouts. The median F/K on 7 shared T completions is 0.8095. On 4 shared H completions it is 0.8827. T meets the preregistered engineering criterion. H fails it through lost coverage. PS is 2.67% slower and V2 is nearly tied with a small loss. These are single observations. No causal or universal performance ranking follows.

On PL2 both learners first checked cost four on call three. F ruled out cost at most two and timed out asking whether cost at most three is attainable. Returned translation intervals for its first four calls total about 29.02 seconds, against 19.33 seconds for the first four K calls. Its total model bytes are slightly lower. A smaller model alone does not predict the deadline outcome. No unreturned phases were reconstructed. The other timeout was PS in the sample-only wide control, with checked cost five before a LEVEL test at gain −3. Both official vectors are null.

For T the cumulative internal K / F times were 62.133 / 48.105 s. Translation intervals sum to 57.560 / 44.903 s, solving intervals to 0.972 / 1.019 s, construction to 2.318 / 1.217 s, internal verification to 0.060 / 0.033 s and external review to 5.183 / 3.017 s. Translation begins before file reading and includes parsing up to the solve callback. Solve runs from that boundary to execution return. JVM startup, transport and other uninstrumented work stay unassigned. They are not a separate measured startup cost. No timeout penalty imputation was used.

## Mechanism decisions

K is the guided narrow Robot setting in the pinned baseline. M removes the independent axis there. The net excess is a paired difference in translated calls. Only the b-only column directly counts dispatches on steps that changed no other coordinate.

| T | K wall | M wall | K/M | K calls | M calls | Excess | b-only steps / calls | K gate redundant by m−Umin |
|---|---|---|---|---|---|---|---|---|
| RA | 2.369 | 2.169 | 1.093 | 6 | 6 | 0 | 0 / 0 | 0 |
| RR | 1.968 | 2.126 | 0.926 | 6 | 6 | 0 | 0 / 0 | 0 |
| PS | 18.710 | 19.264 | 0.971 | 5 | 5 | 0 | 0 / 0 | 5 |
| PL | 28.782 | 19.311 | 1.490 | 5 | 5 | 0 | 0 / 0 | 5 |
| V | 2.018 | 1.868 | 1.081 | 3 | 3 | 0 | 0 / 0 | 3 |
| WA | 2.820 | 1.868 | 1.510 | 7 | 5 | 2 | 1 / 1 | 1 |
| WC | 6.428 | 3.472 | 1.851 | 9 | 6 | 3 | 2 / 2 | 1 |

K/M has median 1.093 with no new or lost completion. Fifteen of 41 K requests have a redundant gate by this sufficient test. The other 26 are inconclusive. K makes five extra calls in total, of which three are in b-only growth steps. The schedule decision is M. The one-dimensional control by itself was slower than K on RR and PS.

The width-three controls use the winning schedule. The bits denote first and sample filters. Narrow is the corresponding M measurement. All shared completions agree in status, directions and scores. The wide-only benefit is insufficient to pay for the wider placement space.

| Input | Narrow | Q00 | Q10 | Q01 | Q11 |
|---|---|---|---|---|---|
| RA | 2.169 | 5.176 | 4.574 | 3.521 | 3.823 |
| RR | 2.126 | 5.777 | 4.975 | 4.273 | 4.273 |
| PS | 19.264 | 28.884 | 29.335 | 30.189 timeout | 28.434 |

| Ratio | RA | RR | PS | Shared median | New / lost | Supported |
|---|---|---|---|---|---|---|
| Q00/M | 2.387 | 2.717 | 1.499 | 2.387 | 0 / 0 | False |
| Q10/M | 2.109 | 2.340 | 1.523 | 2.109 | 0 / 0 | False |
| Q10/Q00 | 0.884 | 0.861 | 1.016 | 0.884 | 0 / 0 | True |
| Q01/M | 1.624 | 2.010 | NA | 1.817 | 0 / 1 | False |
| Q01/Q00 | 0.680 | 0.740 | NA | 0.710 | 0 / 1 | False |
| Q11/M | 1.763 | 2.010 | 1.476 | 1.763 | 0 / 0 | False |
| Q11/Q00 | 0.739 | 0.740 | 0.984 | 0.740 | 0 / 0 | True |
| Q11/Q10 | 0.836 | 0.859 | 0.969 | 0.859 | 0 / 0 | True |
| Q11/Q01 | 1.086 | 1.000 | NA | 1.043 | 1 / 0 | True |

The qualification set is empty. Width one has identity catalog counts throughout T. At fixed last predicates on both original and one-dimensional controls, Q01 and Q11 produce identical text for all seven T tasks. The first filter may save table work without reducing the resulting model. For M on RA, Q00 shrinks from 225,488 bytes to 128,598 with both filters. The narrow control takes 80,457 and the frozen direct model takes 79,806. Neither wide placements nor catalogs are used in production.

All cells ran serially on the same host. UTC intervals on the host date 2026-12-22 were 05:48:02–05:50:05 for the axis comparison, 05:52:23–05:55:08 for width three, 06:16:40–06:17:32 for final T and 06:17:32–06:18:56 for paired H. JDK, Python, JAR, limits and temporary storage were fixed. One-minute start-load readings varied from 0.12 to 1.23 across phases. T reused the earlier comparator measurements. Ordering, clock and machine load remain confounders. H shares families with T. This study compares two MacroATLAS implementations. It does not evaluate original ATLAS, establish a fastest method or constitute a large-scale experiment.

[Full measurements, catalogs, calls, proofs and archived work](artifacts/single/) · [Reproduction](REPRODUCING.md)
