# Round four release

[Validation matrix](../../VALIDATION-ROUND4.md) · [Implementation and theory](../../proof-map.md) · [Reproduction instructions](../../REPRODUCING.md)

| File | Contents |
|---|---|
| [Source](MacroATLAS-round4-source.zip) | Clean source for the frozen algorithm commit, both manuscripts, scripts, versioned specifications, libraries and test inputs |
| [Changes](MacroATLAS-round4-changes.zip) | Full-index binary patch against `f92135b`, all changed files, Git sequence, measured-file and patch application report |
| [Evidence](MacroATLAS-round4-evidence.zip) | S0 discrepancies, four external kits, joint run, original models, replay logs, proof artifacts, isolated checker, semantic mutations and clean rerun |
| [Manifest](MANIFEST.json) | Git identity, file counts and SHA-256 values |
| [Archive verification](archive-check.txt) | Output of the separate post-extraction check |

Verify from the repository root with `bash artifacts/round4/verify-archives.sh /path/to/new/directory`. This step uses a fresh directory and the standard library. It checks all file digests, independently recovers the source obligations and bounded optima, checks the models against the replay records and repeats the negative certificate tests. The program does not submit new solver queries during this inspection. To rebuild and run actual solvers, follow [REPRODUCING.md](../../REPRODUCING.md).

The evidence zip preserves input bytes and solver records. In diagnostic text, portable paths replace account and machine paths. `metadata-original-digests.json` records the affected originals. Archive hashes cover the exported files. The source zip omits the historical archives and two machine-specific older acceptance JSON files, available in Git. For the complete joint driver use the Git checkout at the measured commit. For a clean build and selected revalidation use the source zip or the applied patch.
