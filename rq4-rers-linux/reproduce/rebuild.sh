#!/bin/bash
# Working directory is empty, apart from fresh kit/ and a checkout copied under PUBLIC.
set -euo pipefail
test -f "$PUBLIC/protocol/protocol-lock.json"
test ! -e experiment
mkdir -p upstream evidence
cp -r "$PUBLIC"/{experiment,protocol,reproduce} .
chmod -R u+w experiment protocol reproduce
for k in observation-probes preflight; do if test -e "protocol/$k.json"; then mv "protocol/$k.json" "evidence/published-$k.json";fi;done
export KIT="$PWD/kit" EXP="$PWD" LINUX="$U/linux"
export PATH=/usr/lib/jvm/java-21-openjdk-amd64/bin:$PATH
test "$(sha256sum kit/SHA256SUMS | cut -f1 -d' ')" = d0e3c2f7e5caa1d998f05abae5c1fc509d3d5f9b8b9769e952def17405b42a49
bash experiment/build.sh
for phase in inventory sources tasks samples preflight freeze;do
 python3 -B experiment/study.py "$phase" --kit "$KIT" --work "$EXP"
done
cmp prereg/freeze.jsonl "$PUBLIC/prereg/freeze.jsonl"
# Never calls dispatch. Independent new machine seals include local build and time metadata.
