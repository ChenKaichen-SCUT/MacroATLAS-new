# Fifth round distribution

The evaluated revision is [5efcd86](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/5efcd86192264320db795d7a2848b2268fecf938). The [document revision](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/commit/a9fefd10e5947b75cb834c8cb7025917be6fcaca) adds the checked reports, supplementary recounts, PDFs and paper sources. The subsequent distribution commit adds these archives and their independent check record. [S6.json](S6.json) records the R9 result outside the immutable volumes to avoid a circular hash. See [the gate report](../../VALIDATION-ROUND5.md) and [replication instructions](../../REPRODUCING.md).

| Volume | Contents |
|---|---|
| [Source](MacroATLAS-round5-source.zip) | MacroATLAS-new at the document revision. Historical distribution archives and two old account-specific acceptance JSON files remain in Git. Use a full clone for Git ancestry and the older test kits. |
| [Changes](MacroATLAS-round5-changes.zip) | The patch from 1372871 to the exact measured checkout, a separate complete patch through the paper, changed files, hashes, revision history and actual clean application report. Each patch applies to the same base. |
| [Release evidence](MacroATLAS-round5-release-evidence.zip) | joint-05, including native commands and scope tables, migration, inventory, new runs, models, witnesses, replay journals, attacks and the trusted second L4 attribution |
| [Earlier matrices](MacroATLAS-round5-legacy-evidence.zip) | joint-05/previous, the newly executed earlier four rounds, their commands, studies, proofs and model replays |
| [Clean build](MacroATLAS-round5-clean-evidence.zip) | clean05/proof, including JUnit reports, old subset, full new matrix and all independent replays from that build |
| [Support](MacroATLAS-round5-support-evidence.zip) | Supplied external kit with original hashes, extra numeric prefixes on both checkouts, source reproof, native arithmetic checks, intermediate proof, EQ counterexample and diagnostic logs |

The four evidence ZIPs share a single round5-evidence directory. Their member paths are disjoint. Use all six volumes and [MANIFEST.json](MANIFEST.json) together. Every volume carries its own member manifest. Account and host paths in exported diagnostic metadata are portable. The corresponding original digests are included per volume. The missing-file control contains a relocated path in its error text. No task, solver model or ordinary answer was edited for that purpose. The previous experiment artifacts remain in their original commits.

## Verify

From this directory in the Git clone, use new output paths. The script verifies the external checksums, rejects duplicate or escaping members, extracts the six volumes and validates all inner hashes. Providing the base archive additionally checks and applies the two patches separately. It reconciles counts, solver evidence, migration requests and all numeric prefix scores, independently checks the new microdomains and 2,157 old records, then repeats the negative certificate checks. New solver runs are a separate step in REPRODUCING.md. The final check log is [archive-check.txt](archive-check.txt). An initial packaging check detected a directory prefix from the staging area in the index. The index and outer hashes were regenerated with the actual member path before repeating the entire check in a fresh directory.

~~~bash
set -euo pipefail
tmp=$(mktemp -d)
git -C ../.. archive --format=zip --output="$tmp/base.zip" 137287101a9e0a77581067509cf84cad17229735 -- . ':(exclude)artifacts'
sha256sum -c SHA256SUMS
python3 -uB verify_exports.py "$tmp/extracted" "$tmp/base.zip"
~~~

The original staging scripts prepare.py and rebuild.sh are preserved alongside the evidence. prepare.py assumes sibling staging and implementation directories at the measured revision. Use the commands above to check a published distribution without those paths. Rebuilding never requires access to any formal performance run.
