#!/bin/sh
# Only constrained synthetic checks. No original-data learning.
set -eu
: "${OUT:?}" "${KIT:?}" "${BASE:?}"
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
echo "verified all small-domain, process, adversarial and selector checks" >"$logs/done.txt"
