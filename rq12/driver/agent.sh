#!/bin/sh
set -eu
mkdir -p /opt/observe
cd /opt/observe
javac -proc:none --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED -cp /study/A/bin/Atlas.jar -d . /work/exp/driver/Observe.java
printf 'Premain-Class: Observe\n\n' > MANIFEST.MF
jar cfm observe.jar MANIFEST.MF ./*.class
sha256sum observe.jar
