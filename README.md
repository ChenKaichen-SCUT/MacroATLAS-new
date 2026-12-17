# MacroATLAS with strong Until and lexicographic repair

## Round 6 · Release semantics and private-chain audit

[Review and scope](VALIDATION-ROUND6.md) · [Reproduce](spec/round6/reproduce.md) · [Rules](spec/round6/review.tsv) · [Function index](spec/round6/functions.tsv) · [Paper](paper-round6/main.pdf) · [Proof](theory/round6/extensions.pdf) · [Evidence](artifacts/round6/)

Use explicit `--semantics atlas-release` or `--semantics atlas-paper-cost`. The macro default is `--block-width narrow --time-circuit classic`. The enhanced width and profile circuit are independent opt-ins. The R6 verifier requires external inputs and distinguishes internal checks from those including the original options. Use the pinned [R5 release](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/1b359370842d1c8cb75c02d4938c708c59de64b4) for its historical commands and records.

## Round 5 · ATLAS-compatible constrained learning

[Validation](VALIDATION-ROUND5.md) · [Archives](artifacts/round5/README.md) · [Reproduce](REPRODUCING.md) · [Language](spec/round5/language.md) · [Semantics](spec/round5/semantics.md) · [Proof map](proof-map.md) · [English paper](paper-round5/main.pdf) · [Supplement](theory/round5/extensions.pdf) · [Counterexamples](docs/round5-counterexamples.md)

Use explicit `--semantics atlas-release --scope-policy final-scope` for the public-tool comparison. The default for historical schema-1 inputs is still `l4`. The release compiler reasons over all declared objects, including components outside the root. It keeps crossing endpoints addressable and replaces private unary words only after proving compatibility with every demanded observation. An uncertain observation causes exact expansion. All evaluation here is constrained correctness work. There is no benchmark dispatch or new runtime comparison.

## Round 4 · Guarded subtree constraints

[Validation](VALIDATION-ROUND4.md) · [Release and archives](artifacts/round4/README.md) · [Reproduce](REPRODUCING.md) · [Semantics](spec/round4/language.md) · [Proof map](proof-map.md) · [English paper](paper-round4/main.pdf) · [Independent supplement](theory/round4/extensions.pdf)

MacroATLAS now checks conditions over the root’s left subtree and the union of both response holes even when a path is absent. A finite proof system licenses each unconditional consequence. Both quotient layers preserve the observable effects of the remaining conditions. An isolated checker reconstructs the input semantics, the derivations, decision records and bounded optimum. All four external correctness matrices passed on the measured snapshot. The results cover 1,323 configurations and make no performance claim.

## Round 3 · Scoped constraints

[Validation report](VALIDATION-ROUND3.md) · [Acceptance records](acceptance-round3.json) · [Grammar and coverage](docs/constraint-coverage.md) · [Proof map](proof-map.md) · [English paper](paper-round3/main.pdf) · [Supplement](theory/extensions.pdf) · [Download and verify](artifacts/round3/README.md)

A universal scopes over explicit conjunctions in its body. The obligation in
`all n: F | root in G` is vacuous on a graph without F. A private F on a
macro edge activates it. Both quotients keep the necessary information.
The binary interval uses only unconditional requirements. All four engines
accept the same schema. See [examples and evidence](docs/extensions.md)
and the [constrained regression protocol](REPRODUCING.md).

## Round 2

[Download the source, patch and evidence](artifacts/round2/README.md) · [Acceptance results](acceptance-round2.json) · [Archive verification log](artifacts/round2/archive-check.txt)

Use a single total-object budget and let hard constraints select the binary interval. For the new mode run the following command after building.

```sh
python3 -B scripts/solve_extensions.py --engine macro --search guided \
  --request examples/extensions/C15.json --output "$(mktemp -d)/guided"
```

Guided search defaults to catalog reuse, strict improvement probes and enhanced stopping. The existing adaptive default and the full and fixed comparators remain available. The independent SMT backend supports `--smt-session incremental`. [CLI and logs](docs/extensions.md) · [Proof map](proof-map.md) · [Joint validation](VALIDATION-ROUND2.md) · [Round 2 manuscript](paper-round2/main.pdf) · [Round 2 theory](theory/round2/extensions.pdf)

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

The build uses the constrained correctness profile. The historical test
inventory and substitutions are documented in [the migration notes](docs/test-migration.md).
The four-way check compares Z3, exhaustive ordered enumeration, ATLAS-B and MacroATLAS.

## Inspect the constrained plan

```sh
python3 -B scripts/run_experiments.py --output "$(mktemp -d)/plan"
```

This validates the selected original hashes, paths and effective constraints.
It writes only a manifest and dispatch count. A real evaluation requires
separate authorization and an execution entry point. Historical mixed-suite
commands are archived at the preceding revision.

The task alphabet uses `U`. Alloy constraints refer to `Until`, for example
`one sig Until0 extends Until {}` and `fact { root = Until0 }`.
The first port is the left operand and the second is the eventual right
operand. The bounds count reachable DAG nodes, including shared nodes once.
For repair, maximize retained distinct direct pairs before minimizing size.
See [the implementation guide](method/README.md) for template restrictions.
