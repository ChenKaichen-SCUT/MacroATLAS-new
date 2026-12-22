#!/bin/sh
# Run from a clean checkout. No dataset operations or historical test matrices.
set -eu
cd "$(dirname "$0")/.."
mvn -B -ntp -s scripts/maven-settings.xml compile org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath \
  -Dmdep.outputFile=target/runtime-classpath.txt -DincludeScope=runtime
echo "724cd5ed894e8ea2df773654db143fbe13144acd42bda2ed0cf833af72c7ec22  lib/AlloyMax-1.0.3.jar" | sha256sum -c -
javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java
python3 -I -B scripts/solve_extensions.py --help
