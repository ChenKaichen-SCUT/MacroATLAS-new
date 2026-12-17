# Round 6 · Release semantics and private-chain audit

[Review and scope](VALIDATION-ROUND6.md) · [Reproduce](spec/round6/reproduce.md) · [Rules](spec/round6/review.tsv) · [Function index](spec/round6/functions.tsv) · [Paper](paper-round6/main.pdf) · [Proof](theory/round6/extensions.pdf) · [Evidence](artifacts/round6/)

Use explicit `--semantics atlas-release` or `--semantics atlas-paper-cost`. The macro default is `--block-width narrow --time-circuit classic`. The enhanced width and profile circuit are independent opt-ins. The R6 verifier requires external inputs and distinguishes internal checks from those including the original options. Use the pinned [R5 release](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/1b359370842d1c8cb75c02d4938c708c59de64b4) for its historical commands and records.

# Reproducing the fifth round

Run on Linux x86-64 or WSL2. Use JDK 21, Maven 3.9.9 with its normal Kotlin dependencies, Git, CPython 3.14 for the project, CPython 3.12 for the independent kit, and TeX Live with pdfLaTeX, XeLaTeX, latexmk, ACM styles and BibTeX. Use a fresh virtual environment. Set PATH so that `python3` and `mvn` resolve to these tools. Maven must honour MAVEN_ARGS to select the historical constrained profile. The application uses the pinned AlloyMax JAR in lib. The paper build has its own bibliography and class. The new proof has no bibliography dependency.

Start in a full Git clone of the published repository. Keep the output outside the clone. The archive check below uses a Git archive of the fixed baseline, verifies both patches in separate directories, re-enumerates the new certificates, recounts actual calls, checks model digests and rechecks the historical independent records. Use the joint command below to run the actual solvers again.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
python3 -B -m pip install z3-solver==4.14.1.0
export PYTHON312="$(command -v python3.12)"
export LIBZ3="$(python3 -B -c 'import pathlib,z3;print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
PUB=$PWD
W=$(mktemp -d)
BASE=137287101a9e0a77581067509cf84cad17229735
MEASURED=5efcd86192264320db795d7a2848b2268fecf938
(cd artifacts/round5 && sha256sum -c SHA256SUMS)
git archive --format=zip --output="$W/base.zip" "$BASE" -- . ':(exclude)artifacts'
python3 -uB artifacts/round5/verify_exports.py "$W/checked" "$W/base.zip"
E5=$W/checked/round5-evidence
KIT5=$E5/kit
# Extract a separate, unchanged R4 source for the prior checker.
mkdir "$W/r4"
python3 -B -m zipfile -e "$W/base.zip" "$W/r4"
R4=$W/r4
(cd artifacts/round4 && sha256sum -c SHA256SUMS)
python3 -B -m zipfile -e artifacts/round4/MacroATLAS-round4-evidence.zip "$W"
E4=$W/round4-evidence
OLD=$E4/old
V1=$OLD/baseline/archive/extension-evidence/kit
R2=$OLD/kit/MacroATLAS-round2-kit
R3=$OLD/kit/MacroATLAS-round3-kit
KIT4=$E4/kit/MacroATLAS-round4-kit
ATLAS=$W/atlas
git clone https://github.com/cmu-soda/ATLAS.git "$ATLAS"
git -C "$ATLAS" checkout --detach e0cd7f88b309126421103d858617a0042138e39c
git clone --no-hardlinks "$PUB" "$W/measured"
cd "$W/measured"
git checkout --detach "$MEASURED"
OUT=$W/joint
python3 -uB scripts/validate_round5.py \
  --profile correctness-constrained --reference-kit "$KIT5" \
  --atlas-root "$ATLAS" --r4-root "$R4" --python312 "$PYTHON312" \
  --v1 "$V1" --r2 "$R2" --r3 "$R3" --r4 "$KIT4" \
  --before "$OLD/baseline" --baseline "$E4/before" --output "$OUT"
~~~

This command requires Git history for ancestry and blob checks. The released source ZIP is also suitable for a stand-alone build. On WSL with Windows TeX the test used the two wrapper names pdflatex and latexmk for the included tex-wsl script with E exported as a writable Windows-mounted staging directory. Native Linux TeX can run directly. The environment logs contain the actual tool identities. The before/after checks cover versioned paths, the upstream Kotlin and library blobs, the complete test kit and runtime digests. The upstream build and pre-SAT probes need the Kotlin Maven dependencies installed by the constrained build.

For a single production invocation after building, keep the engine and semantics explicit. The second command checks the same source independently, including the entire tiny domain. The output directories must be new. L4 is the default for a bare schema-1 request.

~~~bash
for case in M0 M1; do
  f="$KIT5/frozen13/cases/$case.json"
  python3 -B scripts/solve_extensions.py --request "$f" --engine macro \
    --semantics atlas-release --scope-policy final-scope --search guided \
    --reuse both --stop-rule enhanced --sample-quotient on --output "$W/$case"
  python3 -B scripts/verify_source_certificate.py --request "$f" \
    --run "$W/$case" --exhaustive --out "$W/verify-$case"
  python3 -B scripts/solve_extensions.py --request "$f" --engine macro \
    --semantics l4 --search full --output "$W/l4-$case"
done
~~~

Expected final-scope outputs are UNSAT and [1,1]. The historical outputs are [0,2] and [1,2]. Set `--semantics atlas-paper-cost` to isolate the default zero-legal edge cost. Use `--scope-policy first-sat` to inspect the native stopping rule. `--findAny` removes the implicit occurrence and `--expected` requests a separate check among optimal rendered texts. Set `--search fixed --b N` for a prefix. `--search guided` applies only to Macro. The ablation switches are `--first-quotient` and `--sample-quotient`, `--reuse off|catalog|delta|both`, `--stride N` and `--stop-rule classic|enhanced`. The SMT session switch is `--smt-session fresh|incremental`. Consult [the language](spec/round5/language.md) before interpreting a negative input.

The additional programs use fresh subdirectories. The clean script runs 139 explicit JUnit methods, the legacy subset, replay, attacks and the entire new suite. It never invokes the dataset scheduler in solve mode. The mathematical result of the larger original inputs is checked from supplied witnesses and independent bounds only.

~~~bash
CHECK=$PUB/spec/round5/recheck
python3 -uB "$CHECK/independent.py" "$PWD" "$KIT5" "$OUT" "$W/independent"
python3 -uB "$CHECK/prefixes.py" "$PWD" "$KIT5" "$OUT/release" "$W/extra"
java -Djava.library.path=./lib -cp lib/AlloyMax-1.0.3.jar "$CHECK/Soft.java"
CLEAN=$W/checked/applied-MacroATLAS-round5.patch
bash "$E5/rebuild.sh" "$CLEAN" "$KIT4" "$R3" "$W/proof" "$KIT5"
(cd "$CLEAN" && python3 -B "$CHECK/prefixes.py" "$PWD" "$KIT5" "$W/proof/release" "$W/clean-extra")
python3 -B "$CHECK/ledger.py" "$OUT" "$W/proof" "$W/ledger.json"
cp -r "$PUB/theory/round5" "$W/theory"
cp -r "$PUB/paper-round5" "$W/paper"
(cd "$W/theory" && for i in 1 2; do pdflatex -halt-on-error -interaction=nonstopmode extensions.tex; done)
(cd "$W/paper" && latexmk -g -xelatex -interaction=nonstopmode -halt-on-error main.tex)
~~~

The joint-run logs and commands are in joint-05.log, joint-05/commands.jsonl, joint-05/previous/commands, its legacy/commands and each run's event records. Replay is separate from search. Timings and a choice between equal optima can differ. Use objective vectors, complete verified witnesses and individual statuses. The earlier reproduction sections below apply to the corresponding historical commits.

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
