#!/usr/bin/env bash
# Run at the root of the clean selective git archive. All evidence goes outside.
set -euo pipefail
: "$KIT" "$RUN"
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"
mkdir "$RUN"
test ! -e target
mkdir -p target/classes
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained -Dmaven.test.skip=true compile > "$RUN/compile.log"
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained dependency:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt > "$RUN/deps.log"
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
cp="target/classes:lib/AlloyMax-1.0.3.jar:$(cat target/runtime-classpath.txt)"
sha256sum lib/*.jar target/classes/ReleaseSolver*.class
python3 -B - <<'PY'
from pathlib import Path
import sys,json,z3
from hashlib import sha256
import release.search,release.frontend,release.encoding,audit5.certificate,audit5.source,audit5.model,released,release_smt
for mod in (release.search,release.frontend,release.encoding,audit5.certificate,audit5.source,audit5.model,released,release_smt):
    p=Path(mod.__file__).resolve()
    print(p.relative_to(Path.cwd()),sha256(p.read_bytes()).hexdigest())
for f in Path('target/runtime-classpath.txt').read_text().strip().split(':'):
    p=Path(f)
    if 'AlloyMax' in p.name:assert p.resolve()==Path('lib/AlloyMax-1.0.3.jar').resolve()
    print(p.name,sha256(p.read_bytes()).hexdigest())
print(sys.version,z3.get_version_string())
PY
T=tests/iterative
python3 -B "$KIT/R6/check_reader.py"
python3 -B "$KIT/tools/reader_semantics.py"
python3 -B "$T/neg.py" "$RUN/neg"
for test in reading faults duration; do python3 -B "$T/$test.py" "$RUN/$test";done
python3 -B "$T/cross.py"
python3 -B "$T/transport.py" "$RUN/pipes" "$KIT"
python3 -B "$T/pointwise.py"
python3 -B "$T/overlap.py"
printf '1::0\n---\n0::0\n---\nF,G\n---\n[1]\n---\n\n---\nfact { (some F) = not (some G) }\nsoft[2] fact {one F}\n' > "$RUN/good.trace"
printf '1---0---F,G---[1]------fact {true = !G}\n' > "$RUN/bad.trace"
printf '1::0\n---\n0::0\n---\nF\n---\n[1]\n---\n\n---\nfact {root in F}\n' > "$RUN/legacy.trace"
printf '{"schema":1,"trace":"legacy.trace","B":2}' > "$RUN/legacy.json"
cat > "$RUN/options.json" <<'END'
{"b":null,"engine":"macro","semantics":"atlas-release","scopePolicy":"final-scope","search":"guided","firstQuotient":"on","sampleQuotient":"on","reuse":"both","stopRule":"enhanced","smtSession":"fresh","findAny":false,"expected":false,"stride":1,"blockWidth":"3","timeCircuit":"profile"}
END
export PYTHON="$(command -v python3)"
common=(--semantics=atlas-release --mode=macro -T 120 --macro-search=guided --block-width=3 --time-circuit=profile)
java -cp "$cp" cmu.s3d.ltl.extensions.ExtensionMain -f "$RUN/good.trace" --macro-debug "$RUN/positive" "${common[@]}"
java -cp "$cp" cmu.s3d.ltl.app.CLIKt --filename="$RUN/bad.trace" --macro-debug "$RUN/reject" "${common[@]}"
java -cp "$cp" cmu.s3d.ltl.experiment.ExperimentMain --file "$RUN/bad.trace" --macro-debug "$RUN/reject2" "${common[@]}"
for spec in good:positive bad:reject bad:reject2; do
  python3 -I -B scripts/verify_source_certificate.py --request "$RUN/${spec%:*}.trace" --run "$RUN/${spec#*:}" --out "$RUN/ver-${spec#*:}" --config "$RUN/options.json" --timeout-ms 120000 --exhaustive
done
python3 -B scripts/solve_extensions.py --request "$RUN/legacy.json" --engine tiny --search full --output "$RUN/legacy"
python3 -I -B scripts/verify_source_certificate.py --request "$RUN/legacy.json" --run "$RUN/legacy" --out "$RUN/ver-l4" --exhaustive
python3 -B baselines/oracle/extensions.py --semantics atlas-release --request "$RUN/good.trace" --search full --smt-session incremental --output "$RUN/smt"
python3 -B - "$RUN" <<'PY'
from pathlib import Path
import json,sys
from audit5.certificate import verify
d=Path(sys.argv[1])
o=dict(engine='smt',search='full',semantics='atlas-release',scopePolicy='final-scope',b=None,firstQuotient='off',
       sampleQuotient='off',reuse='off',stopRule='classic',smtSession='incremental',stride=1,findAny=False,
       expected=False,blockWidth='narrow',timeCircuit='classic')
print(verify(d/'good.trace',d/'smt',True,config=o,timeout_ms=120000))
for k,expected in [('positive',[1,1]),('smt',[1,1]),('legacy',[2]),('reject',None),('reject2',None)]:
    r=json.loads((d/k/'result.json').read_bytes())
    assert r['objective']==expected and r['status']==('OPTIMAL' if expected else 'INVALID_INPUT')
    print('real',k,r['engine'],r['actualCalls'],r['objective'])
PY
python3 -B "$T/destroy.py" "$RUN/good.trace" "$RUN/positive" "$RUN/options.json" "$RUN/damage"
python3 -B "$KIT/R6/recheck.py" "$KIT/R6/evidence/micro" "$RUN/replay.log" | tee "$RUN/replay.txt"
awk '{s+=$3} END {print "archived runs",NR,"replayed",s; if(NR!=10 || s!=24)exit 1}' "$RUN/replay.txt"
