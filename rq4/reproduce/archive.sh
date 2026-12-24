#!/bin/bash
# Run in the private work tree only, after replay. No original archive, VM disk,
# historical repository, or host environment is included.
set -euo pipefail
file=$1
test ! -e "$file"
tmp=$(mktemp)
trap 'rm -f -- "$tmp"' EXIT
paths=(out vm/official/runs vm/official.serial vm/check/runs vm/check.serial vm/evaluation/runs vm/evaluation.serial probes batch blind audit/m{217,34,85}/{relation.jsonl.gz,logs.jsonl.gz,differences.json,coverage.json,crosscheck.json,properties.json} observer-A.diff observer-S.diff)
if [ -d vm/diagnostic/runs ]; then paths+=(vm/diagnostic/runs vm/diagnostic.serial diagnostic); fi
if [ -d v1 ];then
 paths+=(v1/vm/official/runs v1/vm/official.serial v1/vm/check/runs v1/vm/check.serial v1/protocol v1/dispatch.py)
fi
find "${paths[@]}" -type f -print0 | sort -z > "$tmp"
tar -c --null --no-recursion --files-from "$tmp" | gzip -1 >"$file"
gzip -t "$file"
(cd "$(dirname "$file")" && sha256sum "$(basename "$file")" >"$(basename "$file").sha256")
