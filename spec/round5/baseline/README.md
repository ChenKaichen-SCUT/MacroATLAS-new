# S0 • Evidence before changing any algorithm

The parent is release 137287101a9e0a77581067509cf84cad17229735, including implementation 25ba213882a80a656bb76e3602717ce5bce71c9c. R4 is a byte-preserving git archive. The comparison checkout of cmu-soda/ATLAS is detached at e0cd7f88b309126421103d858617a0042138e39c. Both library fingerprints are 724cd5ed894e8ea2df773654db143fbe13144acd42bda2ed0cf833af72c7ec22. The read-only inventory uses the Git blobs to avoid the checkout's platform newline conversion. Both manifest hashes and upstream blobs matched all 623 rows. 485 plain rows were never decoded into tasks. The other 138 were used only for static and given-witness checks. No performance dispatch. SHA256SUMS binds the submitted guide, kit, code map and prior proof, language, validation and reproduction dependencies to this phase.

## Repeat

Use JDK 21 and CPython 3.12. E contains r4, atlas and kit. Copy this folder's Java and Python probes and edge directory to E. CP is the runtime class path produced by the R4 build, KCP includes the Kotlin 1.7.0 compiler, runtime, annotations and trove4j. R4RUN is the previously archived R4/run directory with A01 decisions. Output directories must be fresh and outside both checkouts.

~~~sh
cd "$E/kit"
python3 -B replay.py --static
python3 -B replay.py --r4 "$E/r4" --original "$E/r4/datasets/original"
cd "$E"
python3 -B pre.py "$R4RUN"
cp0="$E/atlas/lib/AlloyMax-1.0.3.jar:$CP"
mkdir native-bin
java -cp "$KCP" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-reflect -no-stdlib -cp "$cp0" -d native-bin atlas/src/main/kotlin
cp0="$E/native-bin:$cp0"
javac -cp "$cp0" -d native-bin Native.java
java -cp "$cp0" edu.mit.csail.sdg.translator.Native probe kit/{frozen13,extra}/cases/*.trace
java -cp "$cp0" edu.mit.csail.sdg.translator.Native probe2 edge/*.trace
java -cp "$cp0" Grades.java
~~~

## Findings

* attach.txt records the external reference replay, including two SAT4JMax exceptions. native.tsv is a separate run. The probe calls the upstream parser, generator, actual CLI worker and unmodified ScopeComputer and BoundsComputer. Each request gets a separate pre-solve scope report, including unsuccessful commands. The three after-stop commands were evaluated solely to compare final scopes. S04 stops at 3 with FF, but FFF wins at 4. R0/R1 already have effective 5 at request 3. B0 has a single enabled operator signature. Its derived remainder of one rises to two and raises the parent to four. B1 lacks that lower bound.
* B/E/M/R differences follow from the choice of domain or objective. The legacy [2,4] for R counts reachable vertices in the second position. The new four counts all edges. G0 is an admission defect. K0 is a lexical defect. S13 and S14 test where a quantifier ends. S07 needs an internal address, S08–10 distinguish ports, edges and objects, and S15–16 require general relations.
* The lexer and parser inside the pinned JAR distinguish keywords from shadowable constants. See edge.tsv. The raw tool fails on a spaced suffix, a separated annotation and the single-position next equation. More seriously, vary has two identical infinite streams. In the upstream encoding the short trace's last index sees both the global next index and the loop index. The valuation at the former is unconstrained. The resulting SAT assignment classifies X differently on two identical streams. Preserve this raw diagnostic. The defined semantics uses only the trace-local successor.
* grades.tsv pits magnitudes (1,1) against (2,3). Unnumbered rank behaves as zero. A rank-1 maximum beats the unnumbered minimum. Equal-rank gain picks (1,1) in either order. Three identical occurrences still pick (1,1) on this translator, where mathematical occurrence scoring gives (2,3). Single-set repetitions have set semantics. #N=8 and #N<0 both hold at exact size eight with default four-bit arithmetic. See [ATLAS IV and V-F](https://eskang.github.io/assets/papers/icse25-atlas.pdf) for the alternative rank and empty-cost convention and [AlloyMax §4](https://eskang.github.io/assets/papers/fse21_alloy_max.pdf) for conjunct decomposition. Translation exceptions and duplicated objective behaviour are tool observations.
* pre.txt reproduces a certificate defect using copies of A01. The old independent checker accepted both a satisfiable insertion and a contradiction in every query after repairing ordinary hashes, for all three symbolic engines. This affects model attribution even when the enumerated source optimum is correct. T13 explicitly conditions inference on faithful encoding. R5 must check the complete emitted decision.
* Prior audit followed the 134-row implementation map and T01–14. T09's cost domination only protects T11's restricted locks. Its single-root slot proof, all-active-must-reach invariant and last-size bound cannot apply to extra components. The older four drivers culminate in validate_round4 and retain their constrained allowlists. Their reported counts are historical until executed again.
