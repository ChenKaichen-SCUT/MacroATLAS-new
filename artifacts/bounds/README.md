# Frozen evidence

The [Chinese report](../../VALIDATION.md) and [reproduction guide](../../REPRODUCING.md) describe the study. Run `python3 -I -B research/bounds/recheck.py --micro` from the repository root to read the bundles without dispatching learning.

- [registered.zip](registered.zip) contains the 24 exclusive registrations, original streams and measurements, closure record, build inventory and all eight MacroATLAS run directories. The PL2 certificate starts at `registered/C1/M/run/bounds.json`.
- [synthetic.zip](synthetic.zip) contains the clean G5 evidence, including intentionally corrupted copies in the guards directory, raw failure logs, driver smoke and DIMACS snapshots. [Validation logs](validation/) include the checks and cold decisions.
- [Study logs](study/) include the external build, observer compilation, timer and result audit. [Table A](A.csv) describes the default tools. [Table B](B.csv) gives the controlled API comparison. [Table C](C.csv) lists solver events and nanoseconds. [Groups](groups.csv) retains both denominators.
- [Checksums](sha256.json) cover this archive directory except the checksum file itself. The checker independently reconstructs semantics and payloads from the external sources. The snapshot in freeze.json is the original measured build. No stored SAT4J negative is a machine-checked unsatisfiability proof.
