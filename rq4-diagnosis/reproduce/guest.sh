#!/bin/bash
# Run as an ordinary user with read/write access to /dev/kvm.
set -euo pipefail
D=$(dirname "$(realpath "$0")")
case "$1" in
  check) batch=probes ;;
  official) batch=batch ;;
  evaluation) batch=blind ;;
  *) exit 2 ;;
esac
tag=$1
test ! -e "vm/$tag.serial"
if [[ $tag == official ]];then
 env/bin/python -B "$D/seal.py" claim
else
 bash "$D/image.sh" "$batch" "vm/$tag.img"
fi
cd vm
bash "$D/vm.sh" "$tag.img" >"$tag.serial" 2>&1
mkdir "$tag"
# No need to reproduce guest UIDs. Every file byte is checked in rawcheck().
debugfs -R "rdump /runs $tag" "$tag.img" 2>"$tag.rdump"
cd ..
env/bin/python -B "$D/seal.py" verify "$tag"
