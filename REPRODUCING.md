# Reproduction and migration

## Release invocation

Use the [root instructions](README.md) in a clean checkout. One Python command handles both input forms. The production entry no longer imports a comparison engine. Kotlin remains a forwarding launcher. Its classpath is `target/classes` plus the text of `target/runtime-classpath.txt`. The launcher class names are `cmu.s3d.ltl.app.CLIKt`, `cmu.s3d.ltl.extensions.ExtensionMain` and `cmu.s3d.ltl.experiment.ExperimentMain`. Their request and output paths stay relative to the caller.

**Historical JSON without an explicit mode now means atlas-release, final-scope.** A previously implicit L4 request can have a different answer. Explicit selectors, including the release spelling, are rejected. Schema 1 binds a trace and exact nominal B. It optionally accepts typed handles and objectives. A trace path in JSON is relative to the envelope. The frozen source contract documents the supported grammar. Do not substitute an old nominal budget or compare a different objective.

The removed options are `--semantics`, `--scope-policy`, `--engine`, `--materialization`, `--search`, `--stride`, `--b`, `--reuse`, `--stop-rule`, `--first-quotient`, `--sample-quotient`, `--block-width`, `--time-circuit`, `--findAny`, `--expected` and `--smt-session`. Short and historical Kotlin spellings are rejected. Reproduce those requests and the old full, fixed, first-sat, L4 or paper-cost protocols only at the [historical revision](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/07f98be2ce07f9ed824b96cc094b0a60418c76d9). Its [build and reproduction notes](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/blob/07f98be2ce07f9ed824b96cc094b0a60418c76d9/REPRODUCING.md) apply to the old Kotlin suites, comparison engines, old audit and matrix drivers. Do not run those drivers as current validation. The repository retains their inputs and historical evidence unchanged.

## Recheck without learning any original dataset

Use Linux or WSL with the original, unmodified unification kit extracted outside the product. Set `KIT` to the absolute folder containing START.md, `BASE` to a separate checkout of the pinned commit, `OUT` to a fresh scratch directory. The commands below assume a POSIX shell. Use absolute paths.

~~~sh
export REPO="$PWD" ARCHIVE="$PWD/artifacts/single"
export KIT=/absolute/path/to/MacroATLAS-unification
export BASE=/absolute/path/to/checkout-07f98be
export OUT="$(mktemp -d)"
export TMPDIR="$OUT/tmp"
mkdir "$TMPDIR"
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$TMPDIR"
git worktree add --detach "$BASE" 07f98be2ce07f9ed824b96cc094b0a60418c76d9
(cd "$KIT" && sha256sum -c SHA256SUMS)
(cd "$BASE" && sha256sum -c "$KIT/src.sha256")
sha256sum -c "$ARCHIVE/production.sha256"
(cd "$ARCHIVE" && sha256sum -c SHA256SUMS)
python3 -I -B -m zipfile -e "$ARCHIVE/research.zip" "$OUT"
python3 -I -B "$OUT/research/offline.py"
~~~

The base path for worktree creation must be new. Omit the worktree command when the checkout already exists. The actual baseline used a sparse worktree with the paths in `artifacts/single/preflight/paths.txt`. The offline script constructs the temporary checker in a scratch copy and verifies rows against external trace bytes. Independent source enumeration checks each tiny trace. It computes all three decisions from the original row prefixes, checks Robot witnesses and regenerates all paired tables. No SAT invocation is required. The source package contains the frozen production files. The checker's baseline comes from Git. The separate kit supplies the pinned independent answers. Neither comparison code nor reference answers are installed in the solver.

For a clean rebuild and all current constrained synthetic tests only, use a separate new output directory. The script includes the Maven launchers, the Java worker, independent tiny source comparisons, actual circuit valuations, complete small CLI proofs, mutations, injected failures and argument tests. It requires the JDK, Maven and Python on PATH.

~~~sh
export OUT="$(mktemp -d)"
sh tests/single/check.sh
cat "$OUT/validation/done.txt"
~~~

The 4097 sentinel is a generated constrained task. Its two actual positions are checked against the bound allocation. No process-tree RSS is inferred from matrix bytes. An all-input historical campaign is outside this test.

## Recorded study protocol

This section records the completed study for a separately authorized independent replication. The preceding offline check is sufficient for reviewing this delivery. Never append extra trials to the archive.

The actual driver, control patch, fixed-question probes and schedules are isolated in [research.zip](artifacts/single/research.zip). The measurement driver requires environment variables `KIT BASE REPO TRIAL OUT`. The probe additionally uses the basename `trial` for the patched control. Keep the base at the pinned revision and create a separate copy named `trial` outside production with the same sparse paths and original bytes. In that copy apply only `git apply /absolute/path/to/research/remove-axis.patch`. Build the comparison trees with the following command from each root.

~~~sh
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
~~~

For K, the fixed historical command recorded in every corresponding invoke.json is as follows. TASK and DEST are resolved by the driver.

~~~sh
python3 -I -B scripts/solve_extensions.py --request "$TASK" --output "$DEST" --timeout-ms 30000 \
  --semantics atlas-release --scope-policy final-scope --engine macro \
  --materialization progressive --search guided --reuse both --stop-rule enhanced \
  --first-quotient on --sample-quotient on --block-width narrow --time-circuit classic
~~~

The actual phase commands below use `R` for the extracted research directory. Each measurement phase ran once. The driver creates the fresh directories and calls the original readout at 14, 26 and 43 records. For the final phase it expects copies of production.txt and production.sha256 in the scratch OUT. The published implementation must match that manifest. No H task was dispatched before this freeze.

~~~sh
python3 -I -B "$R/measure.py" axis
python3 -I -B "$R/measure.py" quotient
python3 -I -B "$R/probe.py" "$BASE" "$OUT/raw" "$OUT/fixed-K.csv"
python3 -I -B "$R/probe.py" "$TRIAL" "$OUT/raw" "$OUT/fixed-M.csv"
python3 -I -B "$R/measure.py" final
python3 -I -B "$R/direct.py" "$OUT/direct.csv"
python3 -I -B "$R/report.py" "$OUT"
python3 -I -B "$KIT/check_robot.py" "$REPO" --ra "$OUT/raw/27-RA-F/run/result.json" --rr "$OUT/raw/28-RR-F/run/result.json"
~~~

The measurement command in each cell and its UTC timestamp are in `raw.zip`. The control prefix retains a derived legacy field for logging only. Its independent verifier uses the distinct temporary protocol and checks a single count crossing. Q changes width and the two filters on that tree. The public release has none of these settings. The original supplied pilot is an offline preflight only. It contributes no measured rows here.

## Typeset the manuscripts

~~~sh
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
sh scripts/build_theory.sh
~~~

The article has a single source. The theory renderer reads the frozen Markdown derivation and writes `target/supplement/proof.pdf`. Historical composition scripts and manuscript snapshots are not part of either build. This release used TeX Live 2026. The study used OpenJDK 21.0.13.1, Python 3.14.4, Maven 3.9.9, Linux under WSL, the repository JAR, `-Xss16m` and `-Xmx3g`. Writable temporary storage is essential.
