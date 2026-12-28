#!/bin/bash
set -euo pipefail
mkdir -p /tmp/guest
tar -xf /work/guest.tar -C /tmp/guest
mkdir -p /tmp/guest/{dev,sys,proc,scratch,ledger,stage,tmp,rq,root,run,var/tmp,var/log}
printf '127.0.0.1 localhost\n' >/tmp/guest/etc/hosts
chmod 1777 /tmp/guest/{tmp,var/tmp}
mkfs.ext4 -q -F -m0 -d /tmp/guest /tmp/base.ext4 2560M
sha256sum /tmp/base.ext4 /tmp/linux/boot/vmlinuz* /usr/bin/qemu-system-x86_64 >/work/exp/protocol/image.sha256
echo IMAGE_READY
