# Reproducing the scoped correctness closure

Use the delivery checkout for reading the archive. The measured candidate is [f335b0b05c8f4f679296d185fee801c9178f29f1](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/f335b0b05c8f4f679296d185fee801c9178f29f1). The older study below is historical. Its prefix-cnf-2 logs belong to d02bd78. Never mix those logs with prefix-cnf-3.

The recorded environment was Ubuntu under WSL2, Python 3.14.4, Maven 3.9.9, OpenJDK 21.0.13.1. Maven dependencies were locally cached, including Kotlin 1.7.0. Use the tracked AlloyMax JAR with SHA-256 724cd5ed894e8ea2df773654db143fbe13144acd42bda2ed0cf833af72c7ec22. No pip modules, alternate solver or remote answers are required. Do not use -O, PYTHONOPTIMIZE or a populated target directory. Use a writable empty work location outside the source. The archived runs used a dedicated Java temporary directory. Clock values, local paths and process IDs vary by invocation.

## Read-only evidence replay

Run the following from the delivery Git root in Bash. The two exports reproduce the tested input trees. During the recorded execution git archive --format=zip and Python ZipFile.extractall supplied the same bytes. The replay starts no learner, SAT4J or original ATLAS session. It builds the clean candidate, checks the index and budget, independently exhausts the synthetic sources and actual CNF projections, reevaluates all SAT evidence, regenerates the counterexamples on copies and compares 15 reports byte for byte.

~~~bash
set -euo pipefail
unset PYTHONOPTIMIZE PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1
ROOT="$PWD"
REV=f335b0b05c8f4f679296d185fee801c9178f29f1
OLD=d02bd7822a9812bc3af9ddd0af816b21417d0880
E="$(mktemp -d)"
mkdir "$E/base" "$E/clean" "$E/javatmp"
export TMPDIR=/tmp JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=$E/javatmp"
parts=(scripts method/release method/src/main lib pom.xml spec/single theory/single tests/closure tests/bounds tests/single artifacts/closure/baseline.json)
git archive "$OLD" method scripts lib pom.xml tests/single tests/bounds spec/single | tar -x -C "$E/base"
git archive "$REV" "${parts[@]}" | tar -x -C "$E/clean"
(cd artifacts/closure && sha256sum -c SHA256SUMS)
python3 -m zipfile -e artifacts/closure/raw.zip "$E/saved"
(cd "$E/clean" && python3 -B tests/closure/accept.py replay "$E/saved/out" "$E/new-review" "$E/base")
~~~

To check just D01, the following reads an external copy of the exact same request and does no learning. Exhaustion is for the small bounded examples only.

~~~bash
(cd "$E/clean" && python3 -I -B scripts/verify_source_certificate.py \
  --request "$E/saved/out/requests/D01.trace" --run "$E/saved/out/runs/D01" \
  --timeout-ms 30000 --exhaustive)
~~~

## One separately budgeted live acceptance

This is the command used for the live stage. It is an alternative to evidence replay when new dispatches are intended. Prepare a separate clean export and the [pinned ATLAS checkout](https://github.com/cmu-soda/ATLAS/tree/e0cd7f88b309126421103d858617a0042138e39c) at ATLAS. It must be clean and already compiled in the same Linux environment with target/classes, lib/AlloyMax-1.0.3.jar and target/runtime-classpath.txt. Its public learner uses the SAT4JMax configuration with skolemDepth 1, noOverflow false and inferPartialInstance true. The ATLAS installation used here was the existing read-only checkout under bounds-evidence/atlas. No old observer, historical acceptance matrix or dataset driver is invoked. From the same shell as above, set ATLAS to that absolute checkout path.

~~~bash
cd "$ROOT"
export ATLAS
test -n "$ATLAS"
mkdir "$E/frozen"
git archive "$REV" "${parts[@]}" | tar -x -C "$E/frozen"
KIT="$E/saved/out/kit"
OUT="$E/live"
(cd "$E/frozen" && python3 -B tests/closure/accept.py run "$KIT" "$OUT" "$E/base" "$REV")
~~~

The registered run used the identical kit extracted directly from the supplied ZIP. The candidate id seeds the four challenges according to the precommitted grammar. Each of the 22 learning processes has the form `python3 -B scripts/solve_extensions.py --request FILE --output NEW --timeout-ms 30000` with a 40 second outer timeout. The only observer import path for that process is tests/closure/observer. It counts calls under Run.check_sat and times segment checks. Verification uses the isolated public entry above, then the separate pure source and raw byte reader. The driver additionally runs one six-ASK Worker isolation sequence and eight original diagnostic calls. No reserve calls were used. The driver requires new directories, checks input bytes and rejects symlinked requests. See [closure evidence](artifacts/closure/README.md) for the manifest and actual commands.

## Earlier reproduction record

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
