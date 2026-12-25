#!/bin/bash
# G0. Use the four immutable repositories; no official dispatch.
set -euo pipefail
unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS JDK_JAVA_OPTIONS PYTHONPATH PYTHONOPTIMIZE
mkdir -p evidence protocol
export PREVIOUS=199fbe63562f3d92d63286d849dc0700c79e04a4
git -C "$M_REPO" archive "$PREVIOUS" rq4-diagnosis/reproduce/{python_env.sh,build.sh,observe.py,dependencies.py,ReadTask.java,vm.sh} rq4-diagnosis/protocol/{ubuntu.json,pip.txt,conda.json,observer-A.diff,observer-S.diff} |tar -xf - -C upstream
export EXTRAS="$PWD/upstream/rq4-diagnosis/reproduce"
cp "$EXTRAS"/../protocol/* protocol/
bash "$EXTRAS/python_env.sh"
for tag in M A S; do
 var=${tag}_REPO
 rev=$(python3 -c 'import json,sys;print(json.load(open("kit/protocol.json"))["read_only"][sys.argv[1]]["commit"])' "$tag")
 mkdir "$tag"
 git -C "${!var}" archive --format=tar "$rev" | tar -xf - -C "$tag"
 git -C "${!var}" ls-tree -r "$rev" >evidence/"$tag".tree
 python3 -B - "$tag" <<'PY'
from pathlib import Path
import sys,hashlib,os
t=sys.argv[1]
for l in Path('evidence/'+t+'.tree').read_text().splitlines():
 a,p=l.split('\t')
 f=Path(t)/p
 if not f.exists() or f.is_symlink():
    assert f.is_symlink(),p
    b=os.readlink(f).encode()
 else:b=f.read_bytes()
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==a.split()[-1],p
print(t,'verified all exported blobs')
PY
done
mkdir vm
if [[ -n "${DEB_CACHE:-}" ]];then cp "$DEB_CACHE"/*.deb vm;fi
(cd vm && python3 -B "$EXTRAS/dependencies.py") >evidence/deps.log
(cd M && sh scripts/build.sh) >evidence/mavenM 2>&1
(cd A && mvn -B -ntp -s ../M/scripts/maven-settings.xml compile org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt -DincludeScope=runtime) >evidence/mavenA 2>&1
bash "$EXTRAS/build.sh" >evidence/build.log 2>&1
diff -ru --strip-trailing-cr A/src AO/src >observer-A.diff || test $? = 1
diff -ru --strip-trailing-cr S/algorithm_tree_new.py SO/algorithm_tree_new.py >observer-S.diff || test $? = 1
for a in A S;do
 diff -u <(grep -vE '^(---|\+\+\+) ' protocol/observer-$a.diff) <(grep -vE '^(---|\+\+\+) ' observer-$a.diff)
done
sha256sum M/target/classes/ReleaseSolver.class M/lib/*.jar A/bin/Atlas.jar AO/bin/Atlas.jar AO/lib/open-wbo SO/*.py >protocol/binaries.sha256
env/bin/python -B -c 'import spot,z3;print(spot.version(),z3.get_version_string())'
date -u
