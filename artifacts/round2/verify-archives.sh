#!/usr/bin/env bash
# Run on Linux or WSL. Use the Java and Python environment in REPRODUCING.md.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd -P)"
cd "$HERE"
sha256sum -c SHA256SUMS
if [[ $# == 0 ]]; then
    ROOT=$(mktemp -d)
    for name in changes source evidence; do
        python3 -B -m zipfile -e "MacroATLAS-round2-$name.zip" "$ROOT"
    done
elif [[ $# == 1 ]]; then
    ROOT="$(cd "$1" && pwd -P)"
else
    echo 'Use no arguments, or the directory already containing the three extracted trees.' >&2
    exit 2
fi
echo "Extracted files in $ROOT"
for tree in round2-changes MacroATLAS-new round2-evidence; do
    (cd "$ROOT/$tree" && sha256sum -c SHA256SUMS > /dev/null)
    echo "Verified $tree"
done
export EV="$ROOT/round2-evidence"
export R2="$EV/kit/MacroATLAS-round2-kit"
export V1="$EV/baseline/archive/extension-evidence/kit"
export OUT="$EV/joint-01"
export PYTHONDONTWRITEBYTECODE=1
cd "$ROOT/MacroATLAS-new"
export JAR="$PWD/lib/AlloyMax-1.0.3.jar"
export LIBZ3="$(python3 -B -c 'import pathlib,z3; print(next((pathlib.Path(z3.__file__).parent/"lib").glob("libz3.so*")))')"
WORK=$(mktemp -d)
echo "Fresh replay output in $WORK"
set -x
(cd "$R2" && sha256sum -c SHA256SUMS > /dev/null)
(cd "$V1" && sha256sum -c SHA256SUMS > /dev/null)
python3 -B theory/prepare_draft.py --check
python3 -B "$V1/checks/accept.py" verify --out "$OUT/v1/blackbox"
python3 -B "$R2/checks/accept.py" verify --out "$OUT/r2"
python3 -B scripts/round2_audit.py "$OUT/r2" "$R2/cases" "$V1/../joint-01/blackbox"
python3 -B "$R2/checks/replay.py" --run "$OUT/r2" --jar "$JAR" --out "$WORK/replay"
echo 'Archived results and decision replay PASS'
