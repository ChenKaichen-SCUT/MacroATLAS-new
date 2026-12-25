#!/bin/bash
set -euo pipefail
if [[ ! -e source/rebuilt/all-signal-replay.csv ]];then bash experiment/survey.sh;fi
diff -qr source/rebuilt kit/survey/output
python3 -B experiment/check_sources.py
