#!/bin/bash
set -euo pipefail
cd /
cp /work/exp/reproduce/init /init
chmod 755 /init
find study opt/observe -type f -print0 | sort -z | xargs -0 sha256sum >/work/exp/protocol/native.sha256
find opt/f opt/s opt/z usr/lib/jvm -type f -print0 | sort -z | xargs -0 sha256sum >/work/exp/protocol/dependencies.sha256
tar -cf /work/guest.tar --exclude=etc/{hostname,hosts,resolv.conf} init opt usr bin lib lib64 sbin etc ks study
echo 'BASE_TAR_OK'
