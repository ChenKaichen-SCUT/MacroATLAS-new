#!/bin/bash
set -euo pipefail
cd /work
mode=$1; case "$mode" in g0|preflight|batch) ;; *) exit 2;; esac
exec 9>/tmp/rq3-machine.lock
flock -n 9 || exit 3
exec taskset -c 0,2,4,6 qemu-system-x86_64 -L /usr/share/qemu -bios /usr/share/seabios/bios-256k.bin \
 -nodefaults -no-reboot -display none -nic none -serial stdio -m 8192M -cpu host -smp 4,sockets=1,cores=4,threads=1 -accel kvm \
 -kernel /work/env/vmlinuz-7.0.0-56-generic \
 -append "console=ttyS0 root=/dev/vda rw rootfstype=ext4 init=/rq3init loglevel=3 panic=1 rq3=$mode" \
 -drive file=/work/env/guest.ext4,if=virtio,format=raw,snapshot=on \
 -drive file=/work/env/scratch.ext4,if=virtio,format=raw \
 -device virtio-rng-pci \
 -virtfs local,path=/work/ledger,mount_tag=ledger,security_model=none \
 -virtfs local,path=/work/stage,mount_tag=stage,security_model=none,readonly=on
