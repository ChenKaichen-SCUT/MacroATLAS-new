# Reproducing the fourth round

Use a clean Git checkout on x86-64 Linux or WSL2 with JDK 21, Maven 3.9.9, Python 3.14, Git and TeX Live including pdfLaTeX, XeLaTeX, latexmk, BibTeX and the ACM reference style. Maven 3.9 reads MAVEN_ARGS. On WSL with Windows TeX set `PDFLATEX=pdflatex.exe` and `LATEXMK=latexmk.exe`. Use a sibling directory visible to the TeX tools.

## Inspect the distribution independently

Start at the published Git checkout. The verifier needs only Python's standard library and space for a fresh extraction. It checks the immutable kits and original bytes, independently enumerates the recorded tasks, repeats the semantic attacks and verifies replayed model digests. A separate solver run below regenerates the backend decisions.

```bash
set -euo pipefail
export REPO="$PWD" PYTHONDONTWRITEBYTECODE=1
WORK=$(mktemp -d "$REPO/../round4.XXXXXXXX")
export WORK
bash artifacts/round4/verify-archives.sh "$WORK/checked"
E="$WORK/checked/round4-evidence"
OLD="$E/old"
V1="$OLD/baseline/archive/extension-evidence/kit"
R2="$OLD/kit/MacroATLAS-round2-kit"
R3="$OLD/kit/MacroATLAS-round3-kit"
KIT="$E/kit/MacroATLAS-round4-kit"
export E OLD V1 R2 R3 KIT
python3 -B -m pip install z3-solver==4.14.1.0
export LIBZ3="$(python3 -B -c 'import pathlib,z3;print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
export JAR="$REPO/lib/AlloyMax-1.0.3.jar"
```

The old kits can also be obtained from the round-three archive. Verify `artifacts/round3/SHA256SUMS` from that directory, unpack its evidence zip into another directory, set OLD to the extracted `round3-evidence` and reset V1, R2 and R3. The fourth-round evidence includes the old inputs and historical records needed by the driver. Its `before` folder is the newly executed S0 matrix.

## Apply the binary patch and build a clean copy

```bash
mkdir "$WORK/applied"
git archive f92135b317dae5feb0e124dee29b219865ecae2e | tar -x -C "$WORK/applied"
PATCH="$WORK/checked/round4-changes/MacroATLAS-round4.patch"
(cd "$WORK/applied" && git apply --check "$PATCH" && git apply "$PATCH")
bash artifacts/round4/rebuild.sh "$WORK/applied" "$KIT" "$R3" "$WORK/smoke"
```

The clean check used this patched tree with historical artifacts omitted. It compares the exact JVM test IDs, invokes the constrained Python tests, checks Until, reruns the six historical mistakes and six positive controls plus three additional cases across the configuration grid, compares the fixed graphs, and generates fresh inputs to the certificate attacks. The extracted `MacroATLAS-new` source is equivalent for this step. See `clean01/proof/run.log` in the evidence.

## Full joint run

The full driver requires Git and the archived earlier artifacts. The publication adds reports and archives to the measured implementation. To obtain the measured Git head, use a separate local clone at the manifest commit. The original run used the default sibling location for the S0 matrix. The following command names it explicitly.

```bash
git clone --local --no-checkout "$REPO" "$WORK/frozen"
cd "$WORK/frozen"
git checkout --detach "$(python3 -B -c 'import json,os;print(json.load(open(os.environ["REPO"]+"/artifacts/round4/MANIFEST.json"))["implementation"])')"
python3 -B scripts/validate_round4.py \
  --v1 "$V1" --r2 "$R2" --r3 "$R3" --kit "$KIT" \
  --before "$OLD/baseline" --baseline "$E/before" \
  --profile correctness-constrained --output "$WORK/joint"
```

For S0, use another clean clone at `f92135b`. Set REPO and JAR to that checkout, E to a new directory, BASELINE_SCRIPTS to the original evidence directory and KIT to the read-only fourth kit. From the clone run `bash -e "$BASELINE_SCRIPTS/baseline.sh"` and `bash -e "$BASELINE_SCRIPTS/graphbase.sh"`. These check the expected nonzero matrix exit and compare both old discrepancy tables byte for byte. In the original shell after the full run, the independent reference and a sample certificate can be rebuilt as follows.

```bash
(cd "$KIT" && sha256sum -c --quiet SHA256SUMS && python3 -B selftest.py &&
 python3 -B reference.py --jar "$WORK/frozen/lib/AlloyMax-1.0.3.jar" --out "$WORK/native" &&
 cmp truth/rows.json "$WORK/native/rows.json" &&
 cmp truth/table.json "$WORK/native/table.json")
python3 -I -B scripts/verify_source_certificate.py \
  --request "$KIT/cases/GB1.json" --run "$WORK/joint/r4/run/GB1-macro-guided-on" \
  --exhaustive --out "$WORK/gb1"
```

Published diagnostic paths use portable prefixes. `/workspace/project/implementation` denotes the measured checkout and `/workspace/project/round4-evidence` the run root. Resolve its `unpack/round3-evidence` path to OLD. `/home/research` denotes the executing account. The runtime manifests include dependency digests. `metadata-original-digests.json` identifies sanitized diagnostics. Request bytes, traces, query files, solver models, bound proofs and semantic certificates retain their content. The source zip omits historical artifact trees and two old machine-specific acceptance JSON files. Git keeps those files.

The sections below describe earlier releases at their own commits.

# Reproducing scoped MacroATLAS

Use the Git checkout on x86-64 Linux or WSL2. Start at the repository root.
Install JDK 21, Maven 3.9, Python 3.10 or later, Git, pdfLaTeX, XeLaTeX,
latexmk, BibTeX and the ACM bibliography style. The recorded run used
OpenJDK 21.0.13.1, Maven 3.9.9, Python 3.14.4 and TeX Live 2026.
On WSL with Windows TeX set PDFLATEX=pdflatex.exe and LATEXMK=latexmk.exe.
Use a fresh sibling directory visible to the selected TeX tools. Keep
the kits read-only.

## Check the archives and rerun the complete regression

```bash
set -euo pipefail
python3 -m pip install z3-solver==4.14.1.0
export PYTHONDONTWRITEBYTECODE=1
export REPO="$PWD"
export JAR="$REPO/lib/AlloyMax-1.0.3.jar"
export LIBZ3="$(python3 -B -c 'import pathlib,z3; print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
export WORK="$(mktemp -d "$REPO/../round3.XXXXXXXX")"
bash artifacts/round3/verify-archives.sh "$WORK"
export E="$WORK/round3-evidence"
export KIT="$E/kit/MacroATLAS-round3-kit"
export R2="$E/kit/MacroATLAS-round2-kit"
export V1="$E/baseline/archive/extension-evidence/kit"
export OUT="$WORK/fresh"
python3 -B scripts/validate_round3.py \
  --v1 "$V1" --r2 "$R2" --kit "$KIT" \
  --profile correctness-constrained --before "$E/baseline" --output "$OUT"
python3 -B "$E/exported.py" "$OUT"
```

The archive verifier unpacks all three distributions, checks file hashes,
verifies historical and current evidence separately, audits the guided
records and replays decisions. It can also be invoked without an argument
to allocate a temporary extraction directory. Use short paths on Windows.

The original run used a directory named joint-02 beside baseline, so the
--before option was implicit. The runner checks protected paths, selects
exact test IDs, builds the JVM, checks counts and freezes dependencies.
It launches the unchanged external runners for 241 and 327 checks and
the new shell script for 370 checks. These are invocation counts.
Other workers check entries, faults, generation and document builds.
Read joint.json only after successful exit. Failed steps leave logs and
exit records under commands/. Never reuse their output directories.
The export helper checks the legacy JUnit models separately.

## Focused diagnostics

```bash
sh scripts/build.sh
python3 -B scripts/run_experiments.py --output "$WORK/plan"
python3 -B scripts/round3_graphs.py "$WORK/templates" "$KIT"
python3 -B scripts/round3_random.py "$WORK/generated"
python3 -B scripts/round3_contracts.py "$WORK/entry" "$KIT"
python3 -B scripts/check_until.py
python3 -B scripts/check_extensions.py --seed 21267 --output "$WORK/extra"
python3 -B scripts/solve_extensions.py --request "$KIT/cases/T26.json" \
  --engine macro --search guided --reuse both --stop-rule enhanced \
  --sample-quotient on --output "$WORK/improvement"
```

## Rebuild the proofs and paper

```bash
python3 -B theory/round2/prepare_draft.py --check
python3 -B theory/prepare_draft.py --check
sh scripts/build_theory.sh
mkdir "$WORK/manuscript"
cp paper-round3/{main.tex,manuscript-extension.tex,acmart.cls,acmart.bib} "$WORK/manuscript/"
(cd "$WORK/manuscript" && "${LATEXMK:-latexmk}" -g -xelatex -interaction=nonstopmode -halt-on-error main.tex)
```

The new generator writes only paper-round3 when called without --check.
The supplement builds to target/theory/extensions.pdf. The separate
generator in theory/round2 checks the older paper against frozen sources.
The joint run builds to scratch space. Missing characters, duplicate
labels, unresolved citations and overfull boxes fail the log check.
Build dates and PDF identifiers can change between runs.

## Scope and historical records

The experiment entry validates only a candidate manifest against original
paths, categories, digests and effective constraints. It has no execution
worker. The [migration notes](docs/test-migration.md) list historical
checks outside the selected profile. No mixed-suite performance results
are included in the new paper.

The previous workflow is preserved at
[a7836ff](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/a7836fffa4faf03c9a60f772e8f21927ed624927/REPRODUCING.md).
Original experimental data are at
[9b97a502](https://github.com/ChenKaichen-SCUT/MacroATLAS/tree/9b97a5022104bc577ff54da7e1da6f947c1120c5).
The older archives in artifacts/abc and artifacts/round2 are immutable
inputs. Their historical counts belong to the corresponding revisions.
