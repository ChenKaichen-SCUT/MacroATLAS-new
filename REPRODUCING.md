# Reproducing the artifact

All commands run from the artifact root. Stored evidence is read-only input to
analysis. Fresh solver runs go to a new directory and never update `results/raw/`.

## Round 2 joint validation

Use Linux or WSL2 with JDK 21, Maven, Python 3.10 or later, Git, the pinned Z3 package, pdfLaTeX, XeLaTeX, BibTeX and latexmk. Build from the repository root on a filesystem accessible to the selected TeX binaries. Use a fresh output path outside the checkout and both kits. The external runner names and reference inputs are unchanged. The historical unit tests also need access to their pinned upstream source. The default runner does not launch the 623-input performance study.

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
export R2=/absolute/path/to/MacroATLAS-round2-kit
export WORK="$(mktemp -d)"
export REPO="$PWD"
export JAR="$REPO/lib/AlloyMax-1.0.3.jar"
python3 -m pip install z3-solver==4.14.1.0
(cd artifacts/abc && sha256sum -c SHA256SUMS)
python3 -B -m zipfile -e artifacts/abc/MacroATLAS-ABC-evidence.zip "$WORK/archive"
export V1="$WORK/archive/extension-evidence/kit"
export LIBZ3="$(python3 -c 'import pathlib,z3; print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
export OUT="$WORK/joint"
python3 -B scripts/validate_round2.py --kit "$R2" --v1 "$V1" --output "$OUT" 2>&1 | tee "$WORK/joint.log"
```

This run used a checkout on a Windows drive through WSL2, with `export PDFLATEX=pdflatex.exe LATEXMK=latexmk.exe` before the last command. On Linux those variables default to the native commands. Keep the extracted directory structure intact. The historical aggregate test reads the sibling `joint-01/blackbox` under the archived extension-evidence directory. New R2 solvers use only their request, never that history or an answer file.

The driver takes a source snapshot including untracked executable sources, both kits, the original manuscript, dependencies and protected trees. It runs the original validator, waits for the actual build, runs the new external matrix in a separate output and repeats both checks. It records the command, directory and exit code for each step in `commands/`. The earlier runner also stores a JSON record per step in `v1/`. Per-request commands and solver input files are retained. A run is valid only if both source/dependency snapshots agree, every check exits successfully and the final `joint.json` is present. The manuscript build product is compared through the checked-in TeX and separate PDF checks because TeX output metadata may vary.

To check the saved decisions without starting a new learning campaign, set OUT to the expanded joint directory. Choose unused names for replay outputs.

```bash
python3 -B "$V1/checks/accept.py" verify --out "$OUT/v1/blackbox"
python3 -B "$R2/checks/accept.py" verify --out "$OUT/r2"
python3 -B scripts/round2_audit.py "$OUT/r2" "$R2/cases" "$V1/../joint-01/blackbox"
python3 -B "$R2/checks/replay.py" --run "$OUT/r2" --jar "$JAR" --out "$WORK/recheck"
```

The following commands run individual checks after a build. The native models combine raw constraint sections with fixed DAGs. Full replay checks the emitted solver models separately. The Z3 reset checks reuse across shrinking as well as growing limits.

```bash
sh scripts/build.sh
python3 -B baselines/oracle/test_round2.py
python3 -B "$R2/checks/native.py" --jar "$JAR" --out "$WORK/graphs-raw"
python3 -B scripts/round2_native.py --kit "$R2" --native "$WORK/graphs-raw" --out "$WORK/graphs"
python3 -B scripts/round2_random.py "$WORK/random"
python3 -B scripts/round2_study.py "$OUT/r2" "$R2/cases" "$WORK/study"
```

See [incremental interfaces](docs/incremental-study.md), [proof map](proof-map.md) and [CLI](docs/extensions.md) for interpretation. Older releases and the archived ABC validator remain documented below.

## Compositional constraints, complete search and repair

The [archived run](artifacts/abc/README.md) includes the external kit, the
recorded models, all solver replies, and instructions for verifying the
archive or extracting the kit for a fresh run. The [ACM draft](paper-extensions-draft/)
also builds directly with `latexmk -xelatex main.tex` in its directory.

Use the environment below from the repository root. The Java build expects
Maven on PATH, the included AlloyMax jar and the bundled Linux Open-WBO.
The historical Python regressions check a hash-pinned upstream reference in
memory and need network access. The extension solvers operate independently
of the reference answers.

```sh
python3 -m pip install z3-solver==4.14.1.0
export KIT=/absolute/path/to/unpacked-kit
RUN="$(mktemp -d)"
python3 -B scripts/validate_extensions.py --kit "$KIT" --output "$RUN/joint"
```

The runner enables the theory build. Install pdfLaTeX with Latin Modern,
microtype, ams, fancyhdr and hyperref. In WSL with Windows TeX Live on PATH,
export `PDFLATEX=pdflatex.exe` first. The default executable on Linux is
`pdflatex`. The runner saves per-command logs, exit codes, versions,
source hashes and git inventory. It validates the original kit before and
after solving. It uses the external checker only for testing. Its output
directory must be new. The final before/after manifest covers method,
baselines, libraries, pom, scripts, examples and theory.

For a manual run, use a separate fresh directory. These are the corresponding
steps. The reference enumerator is an independent check on the fixtures.

```sh
set -eu
RUN="$(mktemp -d)"
(cd "$KIT" && sha256sum -c SHA256SUMS)
python3 -B "$KIT/checks/reference.py" > "$RUN/reference.log"
python3 -B "$KIT/checks/accept.py" plan
BUILD_THEORY=1 sh scripts/build.sh
python3 -m unittest discover -s baselines/oracle -p 'test_*.py' -v
python3 scripts/check_until.py
python3 scripts/check_extensions.py --seed 21267 --output "$RUN/project"
python3 scripts/solve_extensions.py --request "$KIT/cases/A04.json" --engine macro --output "$RUN/omitted"
python3 -B "$KIT/checks/accept.py" run --repo "$PWD" --out "$RUN/blackbox"
python3 -B "$KIT/checks/accept.py" verify --out "$RUN/blackbox"
(cd "$KIT" && sha256sum -c SHA256SUMS)
git diff --exit-code HEAD -- baselines/atlas datasets results
```

The project checker uses the compiled JUnit classes, regenerates the seeded
tasks, invokes all four real engines, reevaluates their expanded witnesses
and replays the failure-path tests. Neither performance suite is part of this
validation. The historical fixed-budget experiments below are separate.
See [v1 usage](docs/extensions.md) and the [joint report](VALIDATION-EXTENSIONS.md).

To rebuild only the standalone supplement run `sh scripts/build_theory.sh`.
The PDF is written under `target/theory/`. The earlier theory source is archived in `theory/round1/`. To rebuild the English manuscript from the preserved in-repository draft, run

```sh
python3 -B theory/prepare_draft.py
python3 -B theory/prepare_draft.py --check
(cd paper-round2 && "${LATEXMK:-latexmk}" -xelatex -interaction=nonstopmode -halt-on-error main.tex)
```

Edit the English method in `theory/manuscript-extension.tex` and the opening and validation sections in `theory/article-{opening,evidence}.tex`. The generator always starts from `paper-extensions-draft/main.tex`, copies the original class, bibliography and historical figures, and inserts the current method once.

## Strong Until

Use the [quick start](README.md) for the current build and [validation record](VALIDATION.md)
for the checks on the extension. The explicit learner modes use the same
operator alphabet, B, b and objective. Run the following commands from this
repository to replay the original inputs in fresh directories.

```sh
python3 scripts/check_until.py
python3 scripts/run_experiments.py --suite original --output runs/restored-solvers
python3 scripts/run_experiments.py --suite original --kind translation --output runs/restored-translation
python3 scripts/run_experiments.py --suite original --kind oracle --output runs/restored-oracle
```

For one case append `--task 5to10Traces/0154.trace`. The `benchmark` suite
continues to read the historical U-free counterparts. Outputs are never
pooled across suites. A fresh directory is required even on a retry.

The frozen historical evidence is available
[upstream](https://github.com/ChenKaichen-SCUT/MacroATLAS/tree/9b97a5022104bc577ff54da7e1da6f947c1120c5).
Run sections 1 and 5 there, including the archival statistics, figures and
anonymous export. This fork carries no historical results tree. The six
original oracle tests include one read of the pinned small-case reference
CSV, verified in memory by SHA-256 if the archive is absent.

## Environment

Recommended platform: x86-64 Linux. The paper reports Ubuntu 22.04, an Intel
i7-13700F, and 96 GB RAM. Timing and timeout outcomes can change on other hardware.
The Dockerfile uses Ubuntu 22.04 and OpenJDK 8. OS security package revisions may
advance; the runtime records `java -version` for each new campaign.

| Component | Version |
| :--- | :--- |
| Kotlin | 1.7.0 |
| AlloyMax | 1.0.3, bundled JAR |
| Open-WBO | 2.1, bundled Linux executable |
| Z3 | **4.14.1**, Python distribution `z3-solver==4.14.1.0` |
| Python | 3.10 or newer |
| Maven | 3.6 or newer |

### Docker

```sh
docker build -t macroatlas-artifact .
docker run --rm --init macroatlas-artifact
```

Docker Desktop on Windows must use Linux containers. Allocate at least 8 GB for
building and smoke tests. For the original 12 GiB per-worker performance memory
budget, allocate more than 12 GiB to the Docker VM and run one worker at a time.
Full SMT replay may require 20 GiB for the two documented memory retries.

### Native Ubuntu 22.04

```sh
sudo apt-get update
sudo apt-get install openjdk-8-jdk-headless maven python3 python3-pip libgomp1 zlib1g util-linux
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"
python3 -m pip install -r requirements.txt
sh scripts/build.sh
```

The build uses a public Google-hosted Maven Central mirror because some networks
block the standard Central endpoint. `scripts/maven-settings.xml` contains no
credentials or private repository. Removing `-s scripts/maven-settings.xml` from
the Maven command uses the normal public Maven Central endpoint.

## 1. Recompute tables and check the frozen evidence

This takes seconds and requires only Python's standard library:

```sh
python3 scripts/check_results.py --output output/summary
python3 datasets/select_translation_scopes.py
```

Every manuscript check must pass before summary files are written. The script
verifies the 623 + 1,000 + 12 + 11 input hashes, compares RQ1 objective tuples,
deduplicates RQ2 by task, recomputes its ratios from backend counts, checks PAR-2
per row, and confirms all performance and scalability sample sizes.

After installing the Python dependencies, verify all archived small-case query
hashes and independently evaluate all 819 SAT witnesses without SMT solving:

```sh
python3 scripts/check_witnesses.py
```

Regenerate data-equivalent visualizations and tables:

```sh
python3 scripts/plot_results.py --output output/presentation
```

The manuscript's original SVG figures are in `results/figures/`. The script
generates SVGs from the checked CSVs and compact Markdown/LaTeX tables, with the
same observations and statistics. Layout may differ from the manuscript exports.

## 2. Run smoke examples

On native Linux, after building:

```sh
python3 scripts/run_experiments.py --suite benchmark --limit 1 --output runs/smoke-solving
python3 scripts/run_experiments.py --suite benchmark --kind translation --limit 1 --output runs/smoke-translation
python3 scripts/run_experiments.py --suite benchmark --kind oracle --limit 1 --output runs/smoke-oracle
python3 -m unittest discover -s baselines/oracle -p 'test_*.py'
```

The selected case is `5to10Traces/0000.trace`. Expected values:

| Check | ATLAS-B | MacroATLAS |
| :--- | ---: | ---: |
| Solving status | SAT | SAT |
| Expanded optimum size | 3 | 3 |
| Translation variables | 38,395 | 49,172 |
| Translation clauses | 121,118 | 100,564 |

The independent SMT run returns `OPTIMAL` with size 3 under Z3 4.14.1. The
historical oracle integration suite contains six tests, including parsing all 623 inputs,
125 small plain cases, and one example from each official constraint profile.

### Save Docker outputs

Create an empty directory named `output`, then run:

```sh
docker run --rm --init --memory=12g --memory-swap=12g \
  -v "$(pwd)/output:/output" macroatlas-artifact \
  python3 scripts/run_experiments.py --suite benchmark --limit 1 --output /output/smoke
```

In PowerShell use `-v "${PWD}/output:/output"` and put the command on one line.
Do not mount over `/artifact`; the image already contains its compiled classes
and dependency classpath. Native runs use the local `target/` directory.

## 3. Replay learning and translation experiments

```sh
# RQ1 learners on the 1,000 frozen small inputs (original tiny JVM heap: 2 GiB).
python3 scripts/run_experiments.py --suite small --heap 2g --output runs/rq1-small-learners

# RQ2, both representations at the stored per-instance expanded-size scope.
python3 scripts/run_experiments.py --suite benchmark --kind translation --output runs/rq2

# RQ3, both methods on all 623 inputs, including their recorded B/b bounds.
python3 scripts/run_experiments.py --suite benchmark --output runs/rq3

# RQ4, both methods on all 12 certified unary-growth inputs.
python3 scripts/run_experiments.py --suite unary --output runs/rq4

# Discussion controls (profile runs select MacroATLAS only).
python3 scripts/run_experiments.py --suite binary --output runs/discussion-binary
python3 scripts/run_experiments.py --suite profile --output runs/discussion-profile
```

The runner is serial and starts a fresh JVM for every observation. It records
SAT, UNSAT, TIMEOUT, or ERROR; kills the JVM and native solver process group at
the 180-second wall-clock deadline; and assigns PAR-2=360 to unfinished runs.
The CSV contains measured external wall time and the verifier's status. A timeout
is a censored observation, never a completed 180-second runtime.

RQ2 has separate 120-second emission and 180-second translation limits, matching
the archived campaign configuration. Translation stops in the pre-solve reporter
callback; Open-WBO solving is not included. Repair translation retains hard
constraints and the size objective at the common scope.

The original performance campaign used seven workers pinned to disjoint CPU
sibling pairs, a 4 GiB heap per JVM, and 12 GiB per-worker memory limits. The
portable serial runner keeps the same task semantics, heap, and deadlines but
does not recreate that scheduling history. Use `--cpu <cpu-list>` for explicit
affinity, and a container or cgroup with swap disabled for memory isolation.
`configuration.json` records each replay's settings. Full replay can take hours;
the oracle can take days when run serially.

## 4. Replay independent SMT checks (Z3 4.14.1)

```sh
python3 scripts/run_experiments.py --suite small --kind oracle --output runs/rq1-small-oracle
python3 scripts/run_experiments.py --suite benchmark --kind oracle --output runs/rq1-benchmark-oracle
```

The runner checks the exact runtime version and rejects anything other than
4.14.1. Each query and satisfying witness is saved; the concrete verifier checks
each SMT witness independently of the encoding.

For the small inputs, the per-query timeout is 30 seconds. For benchmark inputs,
the final archived configuration uses 1,500 seconds per SMT query and 4,500
seconds per case, with a 5 GiB address-space limit. Two cases were retried with a
20 GiB limit: `baseTest/0019.trace` and `baseTest/0040.trace`. A single-case replay
can select either input with `--task` and `--oracle-memory-gib 20`.

### Historical evidence qualifications

The final benchmark evidence incorporates resumed and retried campaigns. Their
limits and attempt accounting are retained in `results/evidence/oracle/`.
The manuscript describes the SMT budget as 1,500 seconds per instance; the
archived configuration distinguishes a 1,500-second query deadline from a
4,500-second case deadline. The reproduction commands follow the recorded
configuration and do not relabel earlier attempts as a single run.

The artifact's required SMT version is 4.14.1, consistent with the manuscript.
The stored small-case audit archive contains original records bearing version
4.14.2. Those historical fields are preserved as recorded, not relabeled as
4.14.1. They are not a claim that those historical invocations used the pinned
reproduction environment. New commands and integration tests require 4.14.1.

Large-case evidence includes final per-case results, exact-size check hashes,
and all recorded attempts. Full large-case SMT query/witness payloads are not
present in the supplied repository snapshot; fresh replay emits them. The
small-case query/witness payloads are included in a compact archive. An absent
payload is not represented as an independently replayed proof.

## 5. Export the anonymous package

```sh
python3 scripts/export_artifact.py --output output/macroatlas-anonymous.zip
```

The exporter includes only the documented source, data, results, and setup files.
It excludes Git history, targets, caches, local runs, temporary files, and this
output directory; scans included text and archive contents; and writes a SHA-256
file manifest. Publish the ZIP through an anonymous review channel. A ZIP cannot
make an author-identifying hosting URL or old Git commits anonymous.
