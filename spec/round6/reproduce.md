# R6 reproducibility

The pinned baseline is `1b359370842d1c8cb75c02d4938c708c59de64b4`. The producer and checker are at `8214f3f`. Run the following in the repository root of the delivered revision. The [supplied kit](../../tests/round6/MacroATLAS-R6-kit.zip) is sealed. Its README is byte-identical to the supplied guide. Its fixtures and results are consumed only by tests. No production module reads this package.

## Inspect the evidence without solving

The index and the offline verifier use the standard library. Assertions must be enabled. Output paths must be fresh. These commands use Linux or WSL.

~~~bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"
export OUT=$(mktemp -d)
export KIT="$OUT/protocol"
python3 -B tests/round6/prepare.py "$KIT"
python3 -B tests/round6/index.py
python3 -B tests/round6/recheck.py artifacts/round6 "$KIT"
sha256sum -c artifacts/round6/SHA256SUMS
~~~

`prepare.py` verifies the ZIP and every listed inner digest. In its disposable copy it sets the explicit enhanced width for the static inventory and three block cases, selects the profile circuit for the latter and saves a sidecar of actual query layouts before temporary cleanup. The reference data, assertions and independent enumeration remain unchanged. The distributed archive is untouched. `recheck.py` validates the 14 preserved extra runs from their external files, reconstructs full decision bytes, enumerates the corresponding source domains, cross-checks the 27 block records against the three settings and compares the saved coverage CSV without touching any original task. It reports the solver replays performed during generation separately from this offline check.

## Build and reproduce the restricted checks

The recorded environment used CPython 3.14.4, Z3 4.14.1, OpenJDK 21.0.13.1 and Maven 3.9.9. Install `z3-solver==4.14.1.0` in a fresh virtual environment, or use the equivalent installed Z3 bindings. The AlloyMax-1.0.3 JAR in `lib` has SHA-256 `724cd5ed894e8ea2df773654db143fbe13144acd42bda2ed0cf833af72c7ec22`. The Maven profile is needed for Kotlin and the JVM transport test. Use the settings file for the classpath goal too. A separate offline attempt without that mirror could not resolve the dependency plugin. The configured goal succeeded. The build retains existing warnings about systemPath and legacy Kotlin APIs.

~~~bash
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained -Dmaven.test.skip=true compile
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained dependency:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt
mkdir -p target/classes
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
java -cp lib/AlloyMax-1.0.3.jar tests/round6/NativeNone.java | tee "$OUT/native.txt"
python3 -B "$KIT/quick.py" "$PWD" --targets --blocks | tee "$OUT/combined.txt"
python3 -B "$KIT/tests/summary_circuit.py" | tee "$OUT/symbolic.txt"
python3 -B "$KIT/tests/fanin.py" > "$OUT/fanin.csv"
python3 -B tests/round6/laws.py "$KIT" | tee "$OUT/local.txt"
python3 -B tests/round6/decisions.py "$KIT" "$OUT/small" | tee "$OUT/decisions.txt"
python3 -B tests/round6/combined.py "$OUT/small" | tee "$OUT/interactions.txt"
~~~

On the development run the mutation that appended a newline first failed the separate byte-count check. The saved traceback is [here](../../artifacts/round6/fault-diagnosis.txt). The final test changes content at constant length to isolate the model check. We reran only the mutation and forwarding stages using `python3 -B tests/round6/decisions.py "$KIT" "$OUT/small" --mutations` with the original solved outputs. The current default runs these stages once after generating the cases. The additional grouped-self check uses a temporary Tiny run. It deliberately supplies an isomorphic but non-topological graph and requires the exact origin error. After tightening that check, the six affected Tiny target cases were also rechecked in isolation. Their outcomes are in [tiny-order.txt](../../artifacts/round6/tiny-order.txt).

The only original-data pass below is appropriate when the observation analysis changes. It reads each listed file once for the inventory procedure, checks its digest, calculates a dictionary and evaluates predetermined graphs. It creates no original decision. For ordinary offline review reuse the saved coverage file instead.

~~~bash
python3 -B "$KIT/tests/inventory.py" "$PWD/datasets/original" > "$OUT/coverage.csv"
cmp "$OUT/coverage.csv" "$KIT/results/coverage.csv"
python3 -B tests/round6/recheck.py "$OUT" "$KIT"
~~~

## One explicit invocation

Supply the independent options from outside the run. The observer controls only how the macro input choices are represented. Setting the two quotient switches to `off off`, `on off` or `on on` at the same width gives the three settings. The usage below reuses a tiny generated constrained fixture.

~~~bash
python3 -B scripts/solve_extensions.py --semantics=atlas-release --request "$OUT/small/inputs/Scope.trace" \
  --engine macro --scope-policy first-sat --search guided --expected --timeout-ms 120000 \
  --block-width narrow --time-circuit classic --output "$OUT/one"
python3 -B scripts/verify_source_certificate.py --request "$OUT/small/inputs/Scope.trace" \
  --config "$OUT/small/inputs/scope.options.json" --timeout-ms 120000 --exhaustive \
  --run "$OUT/one" --out "$OUT/offline"
~~~

An external options JSON is the complete object returned by `release.search.config` before solving. Reusing the guest command file cannot establish independent authority. The timeout is bound separately. Omitting options limits verification to recorded options. Omitting only the timeout leaves an external mathematical configuration check. Use the pinned R5 checkout and its own verifier for historical directories. There is no automatic evidence migration.

## Exact candidate inspection used in development

The initial checks used a detached worktree at the baseline. In these commands `BASE` denotes that separate checkout and `SEALED` a pristine extraction of the original kit. Do not apply either patch to the delivered tree. The two frozen snapshots establish provenance. The final code adds all changes described in the review.

~~~bash
cd "$BASE"
git rev-parse HEAD
git status --short
sha256sum -c "$SEALED/base.sha256"
git apply --check "$SEALED/r6-candidate.patch"
git apply "$SEALED/r6-candidate.patch"
sha256sum -c "$SEALED/candidate.sha256"
python3 -B "$SEALED/quick.py" "$PWD"
export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"
python3 -B "$SEALED/tests/widths.py"
python3 -B "$SEALED/tests/probe_circuit.py"
sha256sum -c "$SEALED/symbolic-base.sha256"
git apply --check "$SEALED/r6-symbolic.patch"
git apply "$SEALED/r6-symbolic.patch"
sha256sum -c "$SEALED/symbolic-candidate.sha256"
python3 -B "$SEALED/tests/summary_circuit.py"
python3 -B "$SEALED/tests/fanin.py"
python3 -B "$SEALED/tests/probe_circuit.py"
~~~

For the baseline observations use `tests/before.py` and `tests/entry.py` of the pristine kit on the unpatched checkout. The five extra source runs used `solve(request, folder, config(engine="tiny",search="full"))` on AliasPort, BadLex, ChoiceJson, Envelope and ValidName JSON files. The cross-check supplied the direct Envelope.trace to `verify` on the Envelope JSON folder with `exhaustive=True`. The candidate-only separating trace is the same input as `small/inputs/Anchor.trace` apart from line breaks. It was run under `search="full"` with both Macro and Tiny. All R6 acceptance checks use the final implementation or a documented unaffected path.

## Typeset the two independent outputs

The production review used copies of these source directories under a fresh staging directory with TeX Live 2026. No older paper was overwritten.

~~~bash
cp -R theory/round6 "$OUT/proof"
cp -R paper-round6 "$OUT/paper"
(cd "$OUT/proof" && pdflatex -halt-on-error -interaction=nonstopmode extensions.tex && pdflatex -halt-on-error -interaction=nonstopmode extensions.tex)
(cd "$OUT/paper" && latexmk -g -xelatex -interaction=nonstopmode -halt-on-error main.tex)
~~~

The [page inventory](../../artifacts/round6/pages.json) records counts from the final PDFs. Rendering was checked with PyMuPDF. Build timestamps and temporary filenames can change without changing the mathematical results.
