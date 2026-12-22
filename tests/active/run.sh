#!/usr/bin/env bash
# Linux, from repository root. verify never starts a learner.
set -euo pipefail
test "$#" = 3 || { echo "usage: bash tests/active/run.sh verify|fresh KIT NEW_DIR"; exit 2; }
mode=$1
case "$mode" in verify|fresh) ;; *) exit 2 ;; esac
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export KIT="$(realpath "$2")"
mkdir "$3"
export E="$(realpath "$3")" REPO="$PWD"
export BASE="$E/base" OUT="$E/out" RELEASE="$PWD/artifacts/active"
imports(){ export PYTHONPATH="$PWD/method:$PWD/scripts:$PWD/baselines/atlas_b:$PWD/baselines/oracle"; }
imports
python3 -B tests/active/registration.py
base=2020d48136598adfb323aa082ea6abe2eac589e2
if test -f "$RELEASE/candidate.txt"; then
  rev=$(head -1 "$RELEASE/candidate.txt")
  (cd "$RELEASE"; sha256sum --quiet -c SHA256SUMS)
  sha256sum --quiet -c "$RELEASE/checks.list"
  (cd "$KIT"; sha256sum --quiet -c SHA256SUMS)
else
  test "$mode" = fresh
  rev=$(git rev-parse HEAD)
fi
if test "$mode" = verify; then
  python3 -B -m zipfile -e "$RELEASE/runs.zip" "$OUT"
  python3 -B tests/active/index.py "$E/reverse.tsv"
  cmp "$E/reverse.tsv" "$RELEASE/reverse.tsv"
  python3 -B tests/active/truth.py "$KIT"
  python3 -B tests/active/cells.py "$KIT" | tail -1
  python3 -B tests/active/offline.py "$KIT" "$OUT" "$rev"
  python3 -B tests/active/robots.py "$KIT" "$OUT/robots" "$E/review"
  python3 -B tests/active/summary.py "$OUT" "$E/stats.json"
  cmp "$E/stats.json" "$RELEASE/stats.json"
  echo "Verified published records $rev"
  exit 0
fi
# Explicit fresh reproduction only. Old preflight is scalar. Archive exactly two raw inputs.
mapfile -t files < tests/active/paths.txt
git diff --exit-code "$rev" -- "${files[@]}"
mkdir "$BASE" "$E/clean"
git archive "$rev" -- "${files[@]}" | tar -xf - -C "$E/clean"
mapfile -t old < <(git show "$base":tests/iterative/paths.txt | grep -v '^tests/')
git archive "$base" -- "${old[@]}" datasets/original/robot/RAtrace/final21.trace datasets/original/robot/RRtrace/order.trace | tar -xf - -C "$BASE"
(
mkdir -p "$OUT"/g0
cd "$BASE"; imports
(cd "$KIT"; sha256sum -c SHA256SUMS) > "$OUT/g0/kit"
sha256sum datasets/original/robot/RAtrace/final21.trace datasets/original/robot/RRtrace/order.trace > "$OUT/g0/allow"
{ mvn -v;java -version;python3 -V;sha256sum lib/*.jar;env |grep MACROATLAS || true; } > "$OUT/g0/env" 2>&1
python3 -B "$KIT/tools/micro.py" > "$OUT/g0/micro"
for t in compare_source catalog_probe check_robot check_hand_graphs; do python3 -B "$KIT/tools/$t.py" "$BASE" > "$OUT/g0/$t"; done
tail -2 "$OUT/g0/compare_source"; cat "$OUT/g0/allow" "$OUT/g0/catalog_probe"
python3 -B - datasets/original/robot/RAtrace/final21.trace datasets/original/robot/RRtrace/order.trace <<'PY' | tee "$OUT/g0/preflight"
import sys,pathlib,json
from release import frontend,domain,search,blocks
for name in sys.argv[1:]:
 f=pathlib.Path(name);d=f.read_bytes();s=frontend.split(d)
 p=frontend.compile_bytes(json.dumps(dict(schema=1,trace=f.name,B=s["B"])).encode(),d)
 a=domain.allocate(p,p["B"])
 print(f,p["n"],p["ops"],p["budget"],len(p["traces"]),a,domain.bound(p,a,'atlas-release',True))
 try:search.capacity(p,a,'macro')
 except search.MissingDecision as e:print(str(e))
 print(p["facts"])
PY
)
mkdir -p target/classes
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
sha256sum target/classes/ReleaseSolver*.class > "$OUT/g0/classes"
t=tests/active
python3 -B "$t/truth.py" "$KIT" > "$OUT/g0/checker-first"
python3 -B "$t/attacks.py" > "$OUT/g0/negative-first"
python3 -B "$t/cells.py" "$KIT" > "$OUT/cells"
python3 -B "$t/catalogs.py" "$BASE" > "$OUT/catalogs"
python3 -B tests/iterative/pointwise.py > "$OUT/points"
python3 -B "$t/batch.py" "$KIT" "$OUT/micro" | tee "$OUT/micro-final"
python3 -B "$t/measures.py" "$OUT/micro" > "$OUT/sizes"
python3 -B "$t/scalars.py" "$OUT/scalars" > "$OUT/scalar-fixed"
python3 -B "$t/deadline.py" "$OUT" > "$OUT/deadline-fixed"
python3 -B "$t/failures.py" "$KIT" "$OUT/errors" > "$OUT/fail"
python3 -B "$t/attacks.py" "$OUT/micro" > "$OUT/attacks-ok"
python3 -B "$t/robots.py" "$KIT" "$OUT/robots" 2>&1 | tee "$OUT/robots.log"
python3 -B "$t/index.py" "$OUT/reverse.tsv"
python3 -B "$t/challenges.py" daa4ffea63ec73313296ff73662bbbd8138d0afc "$OUT/first-challenges" --initial
python3 -B "$t/challenges.py" 5f6866d796027e8e1a0bb6a059743bac6bd84ace "$OUT/second-challenges" --second
python3 -B "$t/challenges.py" "$rev" "$OUT/B" 2>&1 | tee "$OUT/B.log"
export REVIEW="$OUT/C"
(cd "$E/clean"; bash tests/active/clean.sh) 2>&1 | tee "$OUT/C.log"
python3 -B "$t/summary.py" "$OUT" "$E/stats.json"
echo "Fresh evidence in $OUT. Inspect the proof mapping and decisions before drawing conclusions."
