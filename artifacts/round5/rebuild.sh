#!/usr/bin/env bash
# Run from an extracted clean source. No external data collection or benchmark runner.
set -euo pipefail
root=$(realpath "$1")
kit=$(realpath "$2")
r3=$(realpath "$3")
out=$(realpath -m "$4")
kit5=$(realpath "$5")
test ! -e "$out"
mkdir -p "$out"
exec >"$out/run.log" 2>&1
set -x
cd "$root"
export PYTHONDONTWRITEBYTECODE=1
export ROUND2_FAULTS="$out/legacy-faults" ROUND2_UNTIL="$out/until" ROUND4_FAULTS="$out/faults"
export LIBZ3="$(python3 -B -c 'import pathlib,z3;print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
for folder in "$kit" "$r3" "$kit5"; do (cd "$folder";sha256sum --quiet -c SHA256SUMS);done
python3 -B scripts/round4_map.py "$kit"
export MAVEN_ARGS=-Dtest=$(python3 -B -c 'import json;print(",".join(n for v in ("","-round4") for n in json.load(open("scripts/correctness-constrained"+v+".json"))["jvm"]))')
sh scripts/build.sh
mkdir "$out/surefire"
cp target/surefire-reports/TEST-*.xml "$out/surefire/"
python3 -B - <<'PY'
from pathlib import Path
from xml.etree.ElementTree import parse
import json
suite=[n for v in ("","-round4") for n in json.load(open("scripts/correctness-constrained"+v+".json"))["jvm"]]
seen=[]
for f in Path("target/surefire-reports").glob("TEST-*.xml"):
    for tc in parse(f).getroot().findall("testcase"):
        assert not any(tc.find(k) is not None for k in ("skipped","error","failure"))
        seen.append(tc.get("classname")+"#"+tc.get("name"))
assert sorted(seen)==sorted(suite) and len(seen)==139
print("checked exact JUnit list",len(seen))
PY
(cd scripts;python3 -B -m unittest -v test_round4)
python3 -B scripts/run_experiments.py --output "$out/planning"
python3 -B scripts/check_until.py
python3 -B "$kit/matrix.py" run --repo "$root" --out "$out/run" --jobs 3 \
  --case GB1 --case GB2 --case GB3 --case RH1 --case RH2 --case MIX \
  --case OK1 --case OK2 --case OK3 --case OK4 --case OK5 --case OK6 \
  --case R02 --case L08 --case M04
python3 -B "$kit/checks/replay.py" --jar "$root/lib/AlloyMax-1.0.3.jar" --run "$out/run" --out "$out/replay"
python3 -B "$kit/graphs.py" --repo "$root" --out "$out/graphs"
mkdir -p "$out/study" "$out/new/P" "$out/new/TZ" "$out/independent"
cp scripts/verify_source_certificate.py scripts/round4_attacks.py "$out/independent/"
python3 -B - "$out/cases" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,"scripts")
from round4_study import generate
generate(Path(sys.argv[1]))
PY
for n in P1 P6 T19 T20; do
  group=TZ
  if [[ "$n" == P* ]];then group=P;fi
  python3 -B scripts/solve_extensions.py --request "$r3/cases/$n.json" --engine macro --search guided \
    --output "$out/new/$group/$n-macro-guided-on"
done
for n in alpha0 alpha2 alpha3 chain protected private inherit; do
  python3 -B scripts/solve_extensions.py --request "$out/cases/$n.json" --engine macro --search guided \
    --output "$out/study/$n-macro"
done
python3 -B scripts/round3_replay.py "$out/aux-replay" "$r3" "$out/study" "$out/new" "$out/faults" "$out/legacy-faults" "$out/until"
cd "$out/independent"
python3 -I -B - "$kit" "$out" <<'PY'
import sys,json
from pathlib import Path
kit,out=map(Path,sys.argv[1:])
sys.path.insert(0,str(Path.cwd()))
from verify_source_certificate import verify,read
results={}
for d in sorted(q.parent for q in (out/"run").glob("*/result.json")):
    req=kit/"cases"/(d.name.split("-")[0]+".json")
    results[d.name]=verify(req,d,True)
assert len(results)==read(out/"run/summary.json")["passed"]==read(out/"run/summary.json")["calls"]
(out/"certificates.json").write_text(json.dumps(results,indent=2)+"\n")
PY
python3 -B round4_attacks.py "$out/attacks" "$out/study" "$out/run" "$out/new"
cd "$root"
python3 -uB - "$kit5" "$out" <<'PY'
import json,sys
from pathlib import Path
sys.path.insert(0,"scripts")
from audit5.joint import suite
from audit5.inventory import inventory
kit,out=map(Path,sys.argv[1:])
print(inventory(kit,out/"inventory"))
print(suite(kit,out/"release"))
PY
echo "clean constrained checks passed"
