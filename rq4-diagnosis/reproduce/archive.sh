#!/bin/bash
# Fresh target only. Archive all official outcomes, including incomplete native files.
set -euo pipefail
file=$1
test ! -e "$file"
tmp=$(mktemp)
trap 'rm -f -- "$tmp"' EXIT
paths=(out vm/official/runs vm/official.serial vm/check/runs vm/check.serial vm/evaluation/runs vm/evaluation.serial probes batch blind audit observer-A.diff observer-S.diff vm/claimed.json schedule-before.json schedule-after.json pairs-kit.json)
for extra in evidence prepare.log assess.log official.log python-env.log commands.json; do
 if test -e "$extra";then paths+=("$extra");fi
done
find "${paths[@]}" -type f -print0 | LC_ALL=C sort -z >"$tmp"
set -o noclobber
tar -c --null --no-recursion --files-from "$tmp" | gzip -1 >"$file"
gzip -t "$file"
tar --compare -zf "$file"
(cd "$(dirname "$file")" && sha256sum "$(basename "$file")" >"$(basename "$file").sha256")
