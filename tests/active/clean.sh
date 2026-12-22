#!/usr/bin/env bash
# C runs only from a fresh selective archive and uses existing original-task evidence.
set -euo pipefail
: "$KIT" "$OUT" "$REVIEW"
test ! -e target
mkdir "$REVIEW"
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"
export PYTHON="$(command -v python3)"
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained -Dmaven.test.skip=true compile > "$REVIEW/build.log"
mvn -B -ntp -s scripts/maven-settings.xml -Pcorrectness-constrained dependency:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt > "$REVIEW/deps.log"
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
cp="target/classes:lib/AlloyMax-1.0.3.jar:$(cat target/runtime-classpath.txt)"
sha256sum -c "$OUT/g0/classes"
sha256sum -c "$OUT/g0/allow"
python3 -B - "$REVIEW" <<'PY'
from pathlib import Path
import sys,json,hashlib
import release.search,release.active_bounds,release.rectangles,release.blocks,audit5.active,audit5.certificate
sys.path.insert(0,"tests/active")
from batch import options
folder=Path(sys.argv[1])
for obj in (release.search,release.active_bounds,release.rectangles,release.blocks,audit5.active,audit5.certificate):
    path=Path(obj.__file__).resolve()
    print(path.relative_to(Path.cwd()),hashlib.sha256(path.read_bytes()).hexdigest())
for jar in Path("target/runtime-classpath.txt").read_text().strip().split(":"):
    path=Path(jar)
    print(path.name,hashlib.sha256(path.read_bytes()).hexdigest())
print("classes",len(list(Path("target/classes").rglob("*.class"))))
(folder/"options.json").write_text(json.dumps(options(),sort_keys=True))
PY
java -cp "$cp" cmu.s3d.ltl.extensions.ExtensionMain -f "$KIT/cases/late.json" --semantics=atlas-release \
  --mode=macro --macro-search=guided --materialization=progressive --macro-debug "$REVIEW/forward" -T 120
python3 -I -B scripts/verify_source_certificate.py --request "$KIT/cases/late.json" --run "$REVIEW/forward" \
  --config "$REVIEW/options.json" --timeout-ms 120000 --out "$REVIEW/forward-check" --exhaustive
printf '1::0---0::0---F,G---[1]------fact {true = !G}\n' > "$REVIEW/invalid.trace"
java -cp "$cp" cmu.s3d.ltl.app.CLIKt --filename="$REVIEW/invalid.trace" --semantics atlas-release \
  --mode macro --macro-search guided --materialization progressive --macro-debug "$REVIEW/invalid" -T 120
python3 -I -B scripts/verify_source_certificate.py --request "$REVIEW/invalid.trace" --run "$REVIEW/invalid" \
  --config "$REVIEW/options.json" --timeout-ms 120000 --out "$REVIEW/invalid-check"
python3 -B tests/active/robots.py "$KIT" "$OUT/robots" "$REVIEW/offline"
python3 -B - "$OUT/robots" "$REVIEW" <<'PY'
from release.backends import Alloy
from pathlib import Path
import sys,json,time,hashlib
robots,folder=map(Path,sys.argv[1:])
def get(f):return json.loads(f.read_bytes())
r=get(folder/"forward/result.json")
assert r["engine"]=="macro" and r["status"]=="OPTIMAL" and r["objective"]==[1,2] and not r["fallback"]
bad=get(folder/"invalid/result.json")
assert bad["status"]=="INVALID_INPUT" and bad["actualCalls"]==0
worker=Alloy(folder/"replay.log")
out=[]
try:
    for name in ["RA","RR"]:
        d=robots/name
        queries=[json.loads(line) for f in sorted(d.glob("scope-*/step-*/queries.jsonl")) for line in f.read_text().splitlines()]
        for q in queries:
            if q["status"]!="UNSAT":continue
            f=d/q["model"]
            assert hashlib.sha256(f.read_bytes()).hexdigest()==q["modelHash"]
            result=worker.execute(f,time.monotonic()+120)
            assert result["status"]=="UNSAT" and result["assignment"]==[]
            print("replayed",name,q["call"],q["query"]["kind"],q["query"]["threshold"],result["status"])
            out.append(dict(case=name,call=q["call"],hash=q["modelHash"],result=result))
        assert any(x["case"]==name for x in out)
finally:worker.close()
(folder/"replay.json").write_text(json.dumps(out,indent=2)+"\n")
PY
