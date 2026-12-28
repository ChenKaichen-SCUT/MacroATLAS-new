#!/bin/sh
# Offline only. Does not invoke any learning code or a solver.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test "$#" = 1 || { echo "usage: sh replay.sh NEW_OUTPUT_DIRECTORY" >&2; exit 2; }
test ! -e "$1" || { echo "Output directory already exists" >&2; exit 2; }
mkdir -p "$1"
out=$(CDPATH= cd -- "$1" && pwd)
cd "$here"
sha256sum -c SHA256SUMS
mkdir "$out/exp"
tar -xf batch.tar -C "$out/exp"
tar -xf ledger.tar -C "$out"
cd "$out/exp"
sha256sum -c --quiet protocol/frozen.sha256
python3 -B verify_plan.py
python3 -B review/recompute.py "$out/ledger" "$out/recomputed"
python3 -B "$here/crosscheck.py" "$out" > "$out/crosscheck.json"
cmp "$out/crosscheck.json" "$here/crosscheck.json"
cd "$out/recomputed"
for f in rq1.csv rq2.csv runs.jsonl rq1.jsonl exceptions.csv paired.csv fractions.csv; do
  cmp "$f" "$out/ledger/review/$f"
done
printf '%s\n' 'Verified raw receipts and exact results.'
