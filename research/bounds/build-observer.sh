#!/bin/sh
set -eu
: "${ATLAS:?}" "${DRIVER:?}"
mkdir "$DRIVER"
M2="$HOME/.m2/repository/org/jetbrains"
ACP="$ATLAS/target/classes:$ATLAS/lib/AlloyMax-1.0.3.jar:$(cat "$ATLAS/target/runtime-classpath.txt")"
COMP="$M2/kotlin/kotlin-compiler/1.7.0/kotlin-compiler-1.7.0.jar:$M2/intellij/deps/trove4j/1.0.20200330/trove4j-1.0.20200330.jar:$M2/kotlin/kotlin-reflect/1.7.0/kotlin-reflect-1.7.0.jar:$M2/kotlin/kotlin-script-runtime/1.7.0/kotlin-script-runtime-1.7.0.jar"
printf '%s\n' "$ACP" > "$DRIVER/atlas.cp"
printf '%s\n' "$COMP" > "$DRIVER/compiler.cp"
java -cp "$COMP:$ACP" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect \
  -classpath "$ACP" -d "$DRIVER" research/bounds/FinalScope.kt
