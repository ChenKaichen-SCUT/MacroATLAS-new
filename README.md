# MacroATLAS with strong Until and lexicographic repair

## Round 2

[Download the source, patch and evidence](artifacts/round2/README.md) · [Acceptance results](acceptance-round2.json) · [Archive verification log](artifacts/round2/archive-check.txt)

Use a single total-object budget and let hard constraints select the binary interval. For the new mode run the following command after building.

```sh
python3 -B scripts/solve_extensions.py --engine macro --search guided \
  --request examples/extensions/C15.json --output "$(mktemp -d)/guided"
```

Guided search defaults to catalog reuse, strict improvement probes and enhanced stopping. The existing adaptive default and the full and fixed comparators remain available. The independent SMT backend supports `--smt-session incremental`. [CLI and logs](docs/extensions.md) · [Proof map](proof-map.md) · [Joint validation](VALIDATION-ROUND2.md) · [Round 2 manuscript](paper-round2/main.pdf) · [Theory](theory/extensions.pdf)

## Complete bounded search

Build with `sh scripts/build.sh` on x86-64 Linux. For the independent oracle
use Python 3.10+ with `z3-solver==4.14.1.0`. To run a complete search and a
fixed-budget comparison in separate fresh directories, use

```sh
RUN="$(mktemp -d)"
python3 scripts/solve_extensions.py --request examples/extensions/A04.json --output "$RUN/b-only"
python3 scripts/solve_extensions.py --request examples/extensions/C15.json --engine macro --output "$RUN/repair"
python3 scripts/solve_extensions.py --request examples/extensions/C15.json --engine macro --b 1 --output "$RUN/fixed"
```

Each `result.json` reports the domain, exact status, ordered objective vector,
certificate, rounds and a topologically numbered witness when feasible.
The default is native macro search. It starts at zero binary nodes and
proves a full-domain result. Specifying `--b` selects a fixed subproblem.
Use `--search full` for a single complete solve. The interface supports
`macro`, `atlas-b`, `tiny` and `smt`. It never invokes the original ATLAS.
The v1 fragment admits typed structure, count comparisons, optional names,
pair or port retention and count minimization or maximization. Minimum DAG
size is always the last priority.

[Input language and examples](docs/extensions.md) · [Proof](theory/extensions.pdf) · [Validation](VALIDATION-EXTENSIONS.md) · [Reproduction](REPRODUCING.md)

### Earlier research artifacts

- [Full manuscript preview](paper-extensions-draft/main.pdf) and [editable TeX](paper-extensions-draft/main.tex)
- [Acceptance matrix](acceptance-summary.json) and [archived evidence and verification instructions](artifacts/abc/README.md)
- [Source changes](artifacts/abc/MacroATLAS-ABC-changes.zip) and [full evidence archive](artifacts/abc/MacroATLAS-ABC-evidence.zip)
- [Extension progress](docs/extension-progress.md) and [strong Until development notes](docs/strong-until-progress.md)

## Strong Until and restored alphabets

MacroATLAS learns size-optimal, structurally constrained LTL syntax DAGs from
positive and negative lasso traces. This version handles strong Until (`U`) as
an ordered binary anchor with independent unary fibers on the two ports.

[Theory and proof](theory/strong-until.pdf) · [Source audit and validation](VALIDATION.md) · [Implementation map](method/README.md) · [Reproduction](REPRODUCING.md)

The source, solver binaries and task inputs derive from
[MacroATLAS at 9b97a502](https://github.com/ChenKaichen-SCUT/MacroATLAS/tree/9b97a5022104bc577ff54da7e1da6f947c1120c5).
Historical results stay in that repository. The two suites below use the same
bounds and trace labels. Each task supplies its own operator alphabet.

| Suite | Input files | Tasks permitting U | Purpose |
| --- | --- | ---: | --- |
| `original` | `datasets/original` | 525 / 623 | Restored benchmark |
| `benchmark` | `datasets/benchmark` | 0 / 623 | Historical U-free comparison |

## Run on x86-64 Linux

Install a JDK, Maven, and Python 3.10 or later. In a Python virtual environment run

```sh
python3 -m pip install z3-solver==4.14.1.0
sh scripts/build.sh
python3 -m unittest discover -s baselines/oracle -p 'test_*.py'
python3 scripts/check_until.py
```

The JVM build includes the historical regressions. One Python regression reads
a pinned, SHA-256-checked CSV from upstream into memory when the historical
archive is absent. The four-way check uses only local inputs. It compares
independent Z3, exhaustive ordered DAG enumeration, ATLAS-B and MacroATLAS.
The Docker image runs this check by default.

## Compare the solvers

```sh
python3 scripts/run_experiments.py --suite original --task 5to10Traces/0154.trace --output runs/original-solvers
python3 scripts/run_experiments.py --suite original --task 5to10Traces/0154.trace --kind oracle --output runs/original-smt
python3 scripts/run_experiments.py --suite original --task 5to10Traces/0154.trace --kind translation --output runs/original-cnf
```

The two learners return `U(x0,x1)` with three reachable nodes. The oracle
checks all smaller sizes. The same example under `--suite benchmark` has
optimum five. Omit `--task` to process the whole suite. Supply a fresh output
directory each time. The runner records input hashes, bounds and solver modes.
Use `--methods macro` to exercise only native macro search. Explicit solving
modes never invoke the unrestricted learner as fallback.

The task alphabet uses `U`. Alloy constraints refer to `Until`, for example
`one sig Until0 extends Until {}` and `fact { root = Until0 }`.
The first port is the left operand and the second is the eventual right
operand. The bounds count reachable DAG nodes, including shared nodes once.
For repair, maximize retained distinct direct pairs before minimizing size.
See [the implementation guide](method/README.md) for template restrictions.
