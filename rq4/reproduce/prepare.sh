#!/bin/bash
# Use a clean directory outside the implementation checkout.
# Arguments: exact unmodified M,A,S git clones, or repos containing those objects.
set -euo pipefail
D=$(dirname "$(realpath "$0")")
for name in M A S; do
 rev=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["pinned"][sys.argv[2]]["rev"])' "$D/../protocol/protocol.json" "$name")
 mkdir "$name"
 git -C "$1" archive --format=tar "$rev" | tar -xf - -C "$name"
 shift
done
curl -fL --retry 3 https://www.rers-challenge.org/2019/problems/industrial/rers_19_industrial_ltl_training_Mar_13th.zip -o rers-ltl.zip
python3 -B "$D/extract.py" rers-ltl.zip raw
ln -s raw/rers_19_industrial_ltl_training r
mkdir vm
(
 cd vm
 python3 -B "$D/dependencies.py" >fetch.log
 if grep -q 'FAIL' fetch.log;then cat fetch.log; exit 1;fi
)
(cd M && sh scripts/build.sh) >mavenM 2>&1
(cd A && mvn -B -ntp -s ../M/scripts/maven-settings.xml compile org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt -DincludeScope=runtime) >mavenA 2>&1
bash "$D/build.sh" >build.log 2>&1
python3 -B "$D/../protocol/make_m217_smoke.py" M/spec/round5/rers/m217.aut smoke-rebuilt
diff -ru "$D/../protocol/example" smoke-rebuilt
env/bin/python -B "$D/models.py"
env/bin/python -B "$D/logic.py"
env/bin/python -B "$D/recheck_programs.py"
env/bin/python -B "$D/cases.py"
bash "$D/guest.sh" check
env/bin/python -B "$D/preflight.py"
env/bin/python -B "$D/freeze.py"
env/bin/python -B "$D/inventory.py"
env/bin/python -B "$D/witness.py"
sha256sum out/protocol/plan.json
