#!/bin/bash
set -euo pipefail
umask 077
folder=$(realpath "$1")
files=(experiment reproduce protocol kit inventory source private tasks sampling public_inputs batch prereg raw blind review M AO/bin/Atlas.jar AO/lib/open-wbo SO/*.py env upstream evidence trial1 vm/stage-batch/root/build.json vm/*.serial)
file=RQ4-RERS-Linux-private.tar.gz
test ! -e "$folder/$file"
grep -q 'OFFLINE REPLAY OK' evidence/replay.log
find "${files[@]}" -type f ! -path evidence/content.sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >evidence/content.sha256
tar -cf - "${files[@]}" |gzip -1 >"$folder/$file"
(cd "$folder";sha256sum "$file" >"$file.sha256")
bash reproduce/restore.sh "$folder/$file" "$2"
