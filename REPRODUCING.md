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
