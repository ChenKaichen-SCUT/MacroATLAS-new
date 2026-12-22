# MacroATLAS

MacroATLAS learns a bounded LTL graph from labelled lassos and relational constraints. It maximizes the supplied priorities lexicographically and minimizes the nonempty global edge set at priority zero, together with any rewards at that rank. The result includes a complete graph with identity bindings and the ordered ports, including strong Until.

**Unmarked input has changed meaning.** Both direct traces and schema-1 JSON now always use `atlas-release` at the original final scope. An old JSON file may parse successfully yet describe a different task under the previous L4 default. Use the [pinned historical checkout](https://github.com/ChenKaichen-SCUT/MacroATLAS-new/tree/07f98be2ce07f9ed824b96cc094b0a60418c76d9) to reproduce historical semantics, commands, tests and proofs. Remove no selector from a historical invocation unless this change of problem is intended. No flag or JSON field can restore the earlier behavior here.

## Build and solve

Use a clean checkout, Python 3.10 or later, JDK 21, a writable JVM temporary directory and Maven 3.9. The production process uses SAT4J 2.3.4 directly from the pinned repository JAR and the Python standard library. From the repository root build once with `sh scripts/build.sh`. Give every invocation a new output directory.

~~~bash
python3 -B scripts/solve_extensions.py \
  --request tests/bounds/fixtures/reference/cases/late.json \
  --timeout-ms 30000 \
  --output runs/example
~~~

The deadline defaults to 120000 ms. The graph budget comes from the input. Only request, output, timeout and help are recognized. Exit zero indicates a complete result, one an incomplete or rejected request and two a command-line or destination error. The Kotlin main classes only forward these arguments. See the [implementation path](method/README.md) and [input contract](spec/single/contract.md).

## Check an existing run

~~~bash
python3 -I -B scripts/verify_source_certificate.py \
  --request tests/bounds/fixtures/reference/cases/late.json \
  --timeout-ms 30000 --run runs/example
~~~

Use the original external input and the actual learning deadline. Only tiny synthetic domains are suitable for the verifier's optional `--exhaustive` switch. The ordinary proof is conditional on the shared grounding and exact backend decisions. Timeout leaves diagnostic records without an official optimum. Read [the evidence contract](spec/single/evidence.md) before interpreting a certificate.

## Evidence and boundaries

The single production path derives necessary structural bounds from typed hard facts, materializes the next operator prefix, and uses one incremental SAT4J instance per loaded prefix. A checked PL2 witness met the cost floor four with one feasibility decision. See the [Chinese delivery report](VALIDATION.md) for the eight-task protocol, the separate default and fixed-scope comparisons and the limits on interpreting ratios.

Read-only replay of all eight measured MacroATLAS certificates and the recorded original outputs is available with `python3 -I -B research/bounds/recheck.py`. Add `--micro` to enumerate the bounded synthetic controls and check all archived query snapshots. No dataset learning is dispatched.

- [Article](paper/main.pdf) and [single LaTeX source](paper/main.tex)
- [Proof](theory/single/derivation.md) and [typeset supplement](theory/single/proof.pdf)
- [Proof and code index](proof-map.md) and [validation report](VALIDATION.md)
- [Reproduction and migration](REPRODUCING.md) and [registered evidence](artifacts/bounds/)

Historical papers, baselines, datasets, evidence and regression suites retain their original provenance. Their scripts can refer to APIs that are no longer installed in the release. Use their pinned commits in separate worktrees.
