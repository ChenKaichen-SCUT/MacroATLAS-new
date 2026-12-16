#!/usr/bin/env bash
# Recheck a published distribution. Unpack only into a fresh directory.
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c SHA256SUMS
if [[ $# == 0 ]]; then
    work=$(mktemp -d)
elif [[ $# == 1 ]]; then
    work=$(realpath "$1")
    test -d "$work" && test -z "$(ls -A "$work")" || { echo 'Expected an empty directory.' >&2; exit 2; }
else
    exit 2
fi
echo "Checking extracted copies in $work"
export PYTHONDONTWRITEBYTECODE=1
for name in changes source evidence; do
    python3 -B -m zipfile -e "MacroATLAS-round3-$name.zip" "$work"
done
for folder in round3-changes MacroATLAS-new round3-evidence; do
    (cd "$work/$folder" && sha256sum --quiet -c SHA256SUMS)
    echo "Verified $folder"
done
E="$work/round3-evidence"
V1="$E/baseline/archive/extension-evidence/kit"
R2="$E/kit/MacroATLAS-round2-kit"
KIT="$E/kit/MacroATLAS-round3-kit"
J="$E/joint-02"
for k in "$V1" "$R2" "$KIT"; do
    (cd "$k" && sha256sum --quiet -c SHA256SUMS)
done
cd "$work/MacroATLAS-new"
export LIBZ3="$(python3 -B -c 'import pathlib,z3; print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
JAR="$PWD/lib/AlloyMax-1.0.3.jar"
D="$work/rechecked"
mkdir "$D"
python3 -B theory/prepare_draft.py --check
python3 -B theory/round2/prepare_draft.py --check
python3 -B - "$J" "$work/round3-changes" <<'PY'
import sys,json,hashlib
from pathlib import Path
j,c=map(Path,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
a=read(c/"application.json")
assert sha(c/"MacroATLAS-round3.patch")==a["patchSha256"]
for name,h in a["trackedAndUntracked"].items():
    assert sha(Path(name))==h==sha(c/"changed"/name),name
for name,h in read(j/"after-source.json").items():
    assert sha(Path(name))==h,name
assert sha(j/"after-source.json")==read(j/"joint.json")["sourceSHA256"]
for x,y in [("before-source","after-source"),("before-frozen","after-frozen"),("runtime-before","runtime-after")]:
    assert sha(j/(x+".json"))==sha(j/(y+".json"))
assert all(row["exit"]==0 for row in read(j/"joint.json")["logs"].values())
for row in read(j/"unit-replay/decisions.json").values():
    assert sha(j/"unit-exports"/row["source"])==row["sha256"] and row["actual"]==row["expected"]
print("Source, binaries, application and exported model hashes verified")
PY
python3 -B "$V1/checks/accept.py" verify --out "$J/v1"
python3 -B "$R2/checks/accept.py" verify --out "$J/r2"
python3 -B scripts/round2_audit.py "$J/r2" "$R2/cases" "$V1/../joint-01/blackbox"
python3 -B "$KIT/check_domains.py" verify --out "$J/new/TZ"
python3 -B "$KIT/audit_guided.py" --repo "$PWD" --results "$J/new" > "$D/guided.json"
python3 -B "$E/independent-records.py" "$KIT" "$J/new" "$D/independent-records.json"
cmp "$D/independent-records.json" "$J/independent-records.json"
ln -s "$J/new" "$D/new"
python3 -B scripts/round3_audit.py "$D" "$KIT" "$E/baseline"
cmp "$D/source-checks.json" "$J/source-checks.json"
cmp "$D/rejected.json" "$J/rejected.json"
replay() {
    python3 -B "$KIT/checks/replay.py" --run "$J/$1" --jar "$JAR" --out "$D/$2"
    cmp "$D/$2/decisions.json" "$J/$3/decisions.json"
}
# Independent replays run in different directories. Keep the extracted inputs unchanged.
replay v1 v1-replay v1-replay & v=$!
replay r2 r2-replay r2-replay & r=$!
for g in G P TZ; do replay "new/$g" "replay-$g" "new/replay-$g"; done
wait "$v"
wait "$r"
mkdir "$D/auxiliary"
for d in faults entry entry3 random random3 omitted until project study; do
    cp -a "$J/$d" "$D/auxiliary/$d"
done
python3 -B scripts/round3_replay.py "$D/auxiliary/replay" "$KIT" "$D/auxiliary"/{faults,entry,entry3,random,random3,omitted,until,project,study}
cmp "$J/aux-replay/decisions.json" "$D/auxiliary/replay/decisions.json"
(cd "$J/unit-replay" && java -Xmx1200m -cp "$JAR" "$work/MacroATLAS-new/scripts/ReplayAux.java" jobs.txt) >"$D/unit.log"
cmp "$D/unit.log" "$J/unit-replay/raw.log"
(cd "$E" && sha256sum --quiet -c SHA256SUMS)
echo 'Round 3 archive verification and real model replays PASS'
