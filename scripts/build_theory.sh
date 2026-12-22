#!/bin/sh
# Older supplements use their own pinned checkouts.
set -eu
cd "$(dirname "$0")/.."
python3 -I -B theory/single/typeset.py target/supplement
