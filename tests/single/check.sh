#!/bin/sh
# Only constrained synthetic checks. No original-data learning.
set -eu
: "${OUT:?}" "${BASE:?}"
export KIT="$PWD/tests/bounds/fixtures"
test ! -e "$OUT/validation"
mkdir -p "$OUT/validation"
logs=$OUT/validation
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/method:$PWD/scripts"
unset PYTHONOPTIMIZE
sh scripts/build.sh >"$logs/build.txt" 2>&1
python3 -I -B tests/single/index.py "$BASE" "$logs" >"$logs/index.txt" 2>&1
python3 -B tests/single/truth.py "$KIT" >"$logs/truth.txt" 2>&1
python3 -B tests/single/cells.py "$KIT" >"$logs/cells.txt" 2>&1
for phase in registration semantics; do
    python3 -B "tests/single/$phase.py" >"$logs/$phase.txt" 2>&1
done
python3 -B tests/single/live.py "$KIT" "$OUT/small" >"$logs/live.txt" 2>&1
python3 -B tests/single/guards.py "$OUT/guards" >"$logs/guards.txt" 2>&1
python3 -B tests/single/entry.py "$KIT" "$OUT/entry" >"$logs/entry.txt" 2>&1
python3 -B tests/bounds/validate.py "$OUT/micro" >"$logs/validate.txt" 2>&1
python3 -B tests/bounds/faults.py "$OUT/faults" >"$logs/faults.txt" 2>&1
python3 -B tests/bounds/isolation.py "$OUT/isolation" >"$logs/isolation.txt" 2>&1
python3 -B tests/bounds/snapshots.py "$OUT" >"$logs/snapshots.txt" 2>&1
jar="$PWD/lib/AlloyMax-1.0.3.jar"
javac -cp "$jar" -d "$OUT" tests/bounds/Cold.java
(cd "$OUT" && java -cp ".:$jar" Cold snapshots/checks.txt) >"$logs/cold.txt" 2>&1
echo "verified all small-domain, process, adversarial and selector checks" >"$logs/done.txt"
