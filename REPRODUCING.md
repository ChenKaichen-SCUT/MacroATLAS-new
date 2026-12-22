# Reproduction and migration

The measured code is [547ded7554fc1f449f0e7e6ee4715c6d9db13969](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/547ded7554fc1f449f0e7e6ee4715c6d9db13969). The delivery adds the report, proof cross-references, manuscript and read-only replay. The previous single-axis study remains at [a955fb0](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/a955fb0ff1a6f87f10da4c846b4c3933c89ea28c). Historical L4 commands use [07f98be](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/07f98be2ce07f9ed824b96cc094b0a60418c76d9). Keep their archived inputs and output directories separate. Unmarked requests here use the final atlas-release scope.

## Default verification without learning

Run from a clean delivery checkout. Use Python 3.10 or later with the standard library. Disable automatic line-ending conversion when checking out the tree. These commands create only temporary working copies. No original input is solved. The optional micro pass takes longer because it also enumerates small source graphs.

~~~bash
python3 -I -B research/bounds/index.py
python3 -I -B research/bounds/recheck.py
python3 -I -B research/bounds/recheck.py --micro
~~~

The first command checks the production and checker hash inventory and theorem references. The next two check archive hashes, 24 registrations in order, invocation bytes, all eight MacroATLAS proofs, original CLI formulas, the six available original API graphs including their time axes, errors, PL2 and the four CSV files. The micro pass additionally checks 79 invocation records and all 118 reconstructed query snapshots against the cold log. It exhausts tiny sources, excluding the 4097 total-scope sentinel. No SAT4J invocation occurs in these three commands.

To inspect the PL2 proof alone, unpack the existing evidence into an empty scratch directory and bind the original bytes externally.

~~~bash
work=$(mktemp -d)
python3 -m zipfile -e artifacts/bounds/registered.zip "$work"
python3 -I -B scripts/verify_source_certificate.py \
  --request datasets/original/peterson/extra_traces/liveness2.trace \
  --run "$work/registered/C1/M/run" --timeout-ms 30000
~~~

## Clean build and synthetic checks

The measured environment was Ubuntu under WSL2, OpenJDK 21, Maven 3.9.9, Kotlin 1.7.0 and Python 3.14.4. See [environment](spec/single/study/environment.txt), [SAT4J interface](spec/single/study/sat4j.txt), [build](artifacts/bounds/validation/build.txt) and [commands](artifacts/bounds/validation/commands.log). Both compilation and execution of the worker use the pinned AlloyMax-1.0.3.jar with SAT4J 2.3.4. The launcher needs a writable JVM temporary directory. Use Git objects from this repository for the following clean export. The G0 export supplies only files for static inventory comparison.

~~~bash
set -eu
work=$(mktemp -d)
export BASE="$work/base" OUT="$work/checks"
mkdir "$BASE" "$OUT" "$work/source" "$work/java"
export JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$work/java"
git archive a955fb0 method scripts lib pom.xml tests spec/single | tar -x -C "$BASE"
git archive 547ded7 method scripts lib pom.xml tests spec/single research/bounds | tar -x -C "$work/source"
(cd "$work/source" && sh -x tests/single/check.sh)
~~~

The actual Windows export used Git ZIP archives and Python zipfile with the same path sets. The shell driver builds the launcher and Java worker, checks the source inventory, runs the synthetic fixtures, tampering and fault tests, reconstructs snapshots and runs Cold.java in a separate offline process. The earlier reference/cases and expected.json bytes are vendored unchanged under tests/bounds/fixtures. No old learner is started. For one ordinary synthetic solve from the delivery checkout use

~~~bash
sh scripts/build.sh
python3 -B scripts/solve_extensions.py --request tests/bounds/fixtures/reference/cases/late.json \
  --timeout-ms 30000 --output "$work/example"
~~~

## Recorded study only

The historical registration is **closed**. Do not redispatch or replace any cell. The following describes the executed commands. The exact argument vectors, cwd, process-group identifiers, monotonic start/end and cleanup, both output streams and dispatch times are in [registered.zip](artifacts/bounds/registered.zip) under `registered/<ID>/<column>`. Its freeze.json stores class and jar digests, candidate file digests, ordered input plan and environment. finish.json records original-tree cleanliness after all calls. [Observer build](artifacts/bounds/study/build-observer.log), [external build](artifacts/bounds/study/atlas-build.txt), [synthetic driver smoke](artifacts/bounds/study/smoke.log) and [external timings](artifacts/bounds/study/dispatch.log) accompany the archive.

The external repository was cloned into a separate worktree with autocrlf disabled and detached at [e0cd7f8](https://github.com/cmu-soda/ATLAS/tree/e0cd7f88b309126421103d858617a0042138e39c). Both raw copies of each allowed file were matched against the [preregistered plan](spec/single/study/plan.json). The study root was `/mnt/e/MacroATLAS/bounds-evidence`. The source export, original checkout, observer and registry used sibling names candidate, atlas, observer and registered. The local build cache and Java temporary directory were outside either checkout. Environment variables below stand for those actual absolute directories. The original build used the project's Maven mirror settings.

~~~text
(cd "$ATLAS" && mvn -B -ntp -s "$REPO/scripts/maven-settings.xml" -DskipTests compile org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt -DincludeScope=runtime)
cd "$E/candidate"
sh -x research/bounds/build-observer.sh
python3 -B research/bounds/smoke.py "$OUT/smoke"
python3 -B research/bounds/registered.py
~~~

Only the last command dispatched original inputs. The study launcher required the clean verification marker, pinned plan digest, two identical raw trees for those inputs, clean external revision and matching candidate inventory. It created one exclusive registry and a flushed exclusive dispatch file before every invocation. It used a new Linux session per cell with the parent as a child subreaper, timed process creation through group termination and separately charged timeout cleanup. There was no data warmup, retry or heap increase. The default CLI's internal child inherited its heap flags. The observer uses one public learn call and reads the existing model. The official command templates and interpretations are in the [Chinese report](VALIDATION.md).

## Manuscripts

The actual build used TeX Live 2026 on Windows with pdflatex, latexmk and Poppler. The following shell equivalents regenerate the same documents. The proof is typeset directly from its Markdown source.

~~~bash
sh scripts/build_theory.sh
cp target/supplement/proof.pdf theory/single/proof.pdf
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
pdftoppm -png -scale-to-x 1000 -scale-to-y -1 paper/main.pdf "$work/article"
pdftoppm -png -scale-to-x 1000 -scale-to-y -1 theory/single/proof.pdf "$work/proof"
~~~
