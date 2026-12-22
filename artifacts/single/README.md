# Evidence index

The [acceptance record](../../VALIDATION.md) interprets these files. [Reproduction](../../REPRODUCING.md) gives the exact commands. The [production pin](production.txt) and [manifest](production.sha256) cover the executable, checker, build, source proof, test programs and 12 original traces. The later documentation commit adds the rendering of that proof and this archive. Use [SHA256SUMS](SHA256SUMS) for all evidence files other than the manifest itself.

| Contents | Location |
|---|---|
| Original 43 ordered driver rows | [rows.jsonl](rows.jsonl) |
| Verified per-cell costs, wall clock, environment drift, file and witness metrics | [runs.csv](runs.csv) and [runs.jsonl](runs.jsonl) |
| T and H matched pairs, separately summarized | [pairs.csv](pairs.csv), [pairs.jsonl](pairs.jsonl), [groups.json](groups.json) |
| All 125 steps and 234 attempted decisions | [steps.csv](steps.csv), [steps.jsonl](steps.jsonl), [queries.csv](queries.csv), [queries.jsonl](queries.jsonl) |
| 14, 26 and 43 row readouts | [axis](axis.json), [quotient](quotient.json), [final](final.json) |
| Changes in call counts, binary-only growth and redundant limits | [axis-diff.csv](axis-diff.csv) |
| Last actual predicate, no backend, whole text hashes | [K](fixed-K.csv), [M](fixed-M.csv), [direct](direct.csv) |
| Independent task-specific checks | [Robot](robot.json) |
| Original process invocations, response streams, source bytes, assignments, Alloy models and verified proof records | [raw.zip](raw.zip) |
| Small CLI runs, controls, deliberate corruptions and induced errors | [micro.zip](micro.zip) |
| Stage records, supplied-kit verification and smoke runs | [preflight](preflight/) |
| Clean build, expanded reverse index, semantic and fault logs | [validation](validation/) |
| Independent measurement driver, temporary patch, probes and non-solving reader | [research.zip](research.zip) |

Each raw cell contains invoke.json, clock.json, audit.json, standard output and a run tree. The frozen driver's stage records retain the actual absolute paths from the measurement machine. Offline verification uses the provided original bytes. Legacy working paths need not exist. Production imports none of the study files.

The preflight pilot checks are solely comparisons against the supplied kit. The pilot contributes no rows to the experiment. No prior timing or reference formula enters learning. The recoverable temporary control is an external patch applied only to 07f98be. Its legacy b field is a derived diagnostic and never an independent predicate. Blank timing and memory columns denote missing measurements. Model bytes are the sum of bytes of dispatched Alloy text including any unfinished call. First positive call number is one-based. Step and query data record all slots and per-answer M and K. The latter are absent on negative or incomplete replies. Counts of representative placements include only unary candidates. Direct options count selectable labels. Work counters describe a directory when it is built. A cache hit does not rebuild that work.

The supplied Robot checker also prints a hypothetical two-coordinate split. For the current solution only the independent witness, retention ceiling and lower bound are relevant. The actual suffix reasons are in the released step records.
