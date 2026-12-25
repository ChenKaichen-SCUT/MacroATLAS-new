#!/bin/bash
# Only a user-authorized start, with a separate plan digest. No retry loops.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
umask 077
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
unset PYTHONOPTIMIZE PYTHONPATH JAVA_TOOL_OPTIONS _JAVA_OPTIONS JDK_JAVA_OPTIONS
export KIT="$PWD/kit" EXP="$PWD"
vault=$(realpath "$1")
test -f "$vault/commitment/committed.json"
cmp prereg/committed.json "$vault/commitment/committed.json"
cmp prereg/freeze.jsonl "$vault/commitment/freeze.jsonl"
cmp prereg/tree.json "$vault/commitment/tree.json"
p=$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["plan"])' "$vault/commitment/committed.json")
test "$p" = "$2"
phase() {
  local stage=$1
  shift
  echo "$(date -u -Iseconds) starting $stage"
  local log=evidence/$stage.log
  if test -e "$log"; then log=evidence/$stage-$(date +%s).log;fi
  python3 -u -B experiment/study.py "$stage" --kit "$KIT" --work "$EXP" "$@" >"$log" 2>&1 || { tail -20 "$log";exit 1; }
  echo "$(date -u -Iseconds) completed $stage"
}
test $# -eq 2 || { test $# -eq 3 && test "$3" = --resume-pending; }
phase dispatch --frozen "$p" "${@:3}"
phase blind
phase summarize
phase replay --offline
bash reproduce/archive.sh "$vault" "$PWD/clean-restore"
echo "$(date -u -Iseconds) clean replay complete"
