#!/bin/bash
# Restore into an empty directory. No QEMU image, model learning or network required.
set -euo pipefail
source_archive=$(realpath "$1")
mkdir "$2"
cd "$2"
(cd "$(dirname "$source_archive")"; sha256sum -c "$(basename "$source_archive").sha256")
tar -xzf "$source_archive"
sha256sum --quiet -c evidence/content.sha256
python3 -B experiment/study.py replay --kit "$PWD/kit" --work "$PWD" --offline
