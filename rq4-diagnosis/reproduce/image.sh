#!/bin/bash
# Arguments: staging dir with calls.json and anonymous inputs, new disk file.
set -eu
D=$(dirname "$(realpath "$0")")
b=vm/stage-$1
test ! -e "$b"
mkdir -p "$b"/{dev,proc,sys,run,root,in,tmp,runs,bin,etc,lib64,lib/x86_64-linux-gnu,M/scripts,M/target,M/lib,AO/bin,AO/lib,SO,env/bin,usr}
cp vm/deps/usr/bin/{busybox,strace} "$b/bin/"
ln -sfn busybox "$b/bin/sh"
ln -sfn /bin "$b/usr/bin"
cp -L /lib64/ld-linux* "$b/lib64"
cp -L /lib/x86_64-linux-gnu/{ld-linux*,libc.so.6,libm.so.6,libdl.so.2,libpthread.so.0,libutil.so.1,libz.so.1,libgcc_s.so.1,libstdc++.so.6,librt.so.1,libresolv.so.2,liblzma.so.5,libffi.so.8,libexpat.so.1,libbz2.so.1*,libuuid.so.1,libtinfo.so.6} "$b/lib/x86_64-linux-gnu/"
cp -L vm/deps/usr/lib/x86_64-linux-gnu/libunwind*.so.* "$b/lib/x86_64-linux-gnu/"
echo 'root:x:0:0:root:/root:/bin/sh' >"$b/etc/passwd"
echo 'root:x:0:' >"$b/etc/group"
echo '127.0.0.1 localhost' >"$b/etc/hosts"
if ! test -e "$b/java"; then mkdir -p "$b/java";tar -chf - --exclude=src.zip -C /usr/lib/jvm/java-21-openjdk-amd64 . | tar -xf - -C "$b/java";fi
cp -L env/bin/python3 "$b/env/bin/python3"
if ! test -e "$b/env/lib"; then cp -a env/lib "$b/env";fi
cp -r M/method "$b/M/"
cp M/scripts/solve_extensions.py "$b/M/scripts/"
cp -r M/target/classes "$b/M/target/"
cp M/lib/AlloyMax-1.0.3.jar "$b/M/lib/"
cp AO/bin/Atlas.jar "$b/AO/bin/"
cp AO/lib/open-wbo "$b/AO/lib/"
cp SO/*.py "$b/SO/"
if grep -Eq '"probe":[[:space:]]*true' "$1/calls.json"; then
 mkdir -p "$b"/{A/bin,A/lib,S};cp A/bin/Atlas.jar "$b/A/bin/";cp A/lib/open-wbo "$b/A/lib/";cp S/*.py "$b/S/"
fi
if [[ "$1" == blind ]]; then
 cp "$D"/{logic,models}.py "$b/root/"
 cp "$D/blind.py" "$b/root/dispatch.py"
else
 cp "$D/dispatch.py" "$b/root/"
fi
# Use a fresh directory for each stage. No host mount or network.
test ! -e "$b/batch"
cp -r "$1" "$b/batch"
chmod 700 "$b"/{batch,root};chmod 711 "$b/runs";chmod 755 "$b"
cat >"$b/init" <<'SH'
#!/bin/sh
/bin/busybox --install -s /bin
export PATH=/env/bin:/java/bin:/bin
mount -t proc proc /proc
mount -t sysfs sys /sys
chmod 1777 /tmp
mkdir -p /dev/shm
mount -t tmpfs tmpfs /dev/shm
{
 uname -a
 cat /proc/meminfo | head -2
 grep -E 'model name|MHz' /proc/cpuinfo
 cat /proc/swaps
 cat /proc/self/cgroup
 for f in /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq; do if test -r "$f"; then cat "$f"; else echo 'cpufreq unavailable'; fi; done
 java -XX:+PrintFlagsFinal -version 2>&1 | grep -E ' ThreadStackSize | MaxHeapSize '
 java -version
 python3 -V
 python3 -B -c 'import z3; print(z3.get_version_string())'
} >/runs/guest.txt 2>&1
cat /runs/guest.txt
python3 -B /root/dispatch.py
sync
poweroff -f
SH
chmod +x "$b/init"
if [[ "$1" != blind ]];then env/bin/python -B "$D/seal.py" stage "$1" "$b";fi
test ! -e "$2" 
truncate -s 32G "$2"
mkfs.ext4 -q -d "$b" -F "$2"
