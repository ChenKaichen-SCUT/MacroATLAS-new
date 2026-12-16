#!/usr/bin/env bash
set -euo pipefail
folder=$(cd "$(dirname "$0")" && pwd)
(cd "$folder"; sha256sum -c SHA256SUMS)
python3 -I -B "$folder/verify_exports.py" "$1"
