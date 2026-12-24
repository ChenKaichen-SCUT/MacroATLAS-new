#!/bin/bash
# Run from the isolated work root with M, A and S from the pinned git archives.
set -eu
D=$(dirname "$(realpath "$0")")
if [ ! -f M/target/classes/ReleaseSolver.class ]; then (cd M && sh scripts/build.sh); fi
python3 "$D/observe.py"
for a in A AO; do
(
 cd "$a"
 if [ ! -f target/runtime-classpath.txt ];then
 mvn -B -ntp -s ../M/scripts/maven-settings.xml compile org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -Dmdep.outputFile=target/runtime-classpath.txt -DincludeScope=runtime
 fi
 mkdir -p bin target/combined
 (cd target/combined
 for j in ../../lib/AlloyMax-1.0.3.jar $(tr : ' ' <../runtime-classpath.txt); do jar xf "$j";done
 cp -r ../classes/* .
 jar --create --date=2025-01-01T00:00:00Z --file ../../bin/Atlas.jar .
 )
 javac -cp bin/Atlas.jar -d bin "$D/ReadTask.java"
)
done
diff -ru A/src AO/src >observer-A.diff || test $? = 1
diff -u S/algorithm_tree_new.py SO/algorithm_tree_new.py >observer-S.diff || test $? = 1
sha256sum A/bin/Atlas.jar AO/bin/Atlas.jar A/lib/* M/lib/*.jar S/algorithm_tree_new.py SO/algorithm_tree_new.py observer-*.diff
