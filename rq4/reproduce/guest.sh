#!/bin/bash
# Run as an ordinary user with read/write access to /dev/kvm.
set -euo pipefail
D=$(dirname "$(realpath "$0")")
case "$1" in
  check) batch=probes; expected="ALL_DONE 28" ;;
  official) batch=batch; expected="ALL_DONE 45" ;;
  evaluation) batch=blind; expected="BLIND_DONE" ;;
  diagnostic) batch=diagnostic; expected="ALL_DONE 2" ;;
  *) exit 2 ;;
esac
tag=$1
test ! -e "vm/$tag.serial"
bash "$D/image.sh" "$batch" "vm/$tag.img"
cd vm
bash "$D/vm.sh" "$tag.img" >"$tag.serial" 2>&1
mkdir "$tag"
# No need to reproduce guest UIDs. Every file byte is checked in rawcheck().
debugfs -R "rdump /runs $tag" "$tag.img" 2>"$tag.rdump"
grep -F "$expected" "$tag.serial"
