#!/bin/sh
set -eu
export LD_LIBRARY_PATH=$PWD/deps/usr/lib/x86_64-linux-gnu
exec deps/usr/bin/qemu-system-x86_64 -nodefaults -no-reboot -display none -nic none -serial stdio -L deps/usr/share/qemu -bios deps/usr/share/seabios/bios-256k.bin -m 8192M -cpu host -smp 4 -accel kvm -kernel deps/boot/vmlinuz-*-generic -append 'console=ttyS0 root=/dev/vda rw rootfstype=ext4 init=/init loglevel=3 panic=1 mitigations=auto' -drive file="$1",if=virtio,format=raw
