#!/bin/bash
set -euo pipefail
test ! -e /home
test ! -e /exp/raw
test ! -e /exp/M
test ! -e /mnt/e
SMV=$PWD/upstream/RERS_LTL
DOT=$PWD/upstream/dot
REBUILT=$PWD/source/rebuilt
test ! -e "$REBUILT"
cd "$KIT/survey"
python3 -B survey_rers.py "$SMV" "$REBUILT"
python3 -B capacity.py "$SMV" "$REBUILT"
python3 -B constructibility.py "$SMV" "$REBUILT"
python3 -B balance.py "$SMV" "$REBUILT"
python3 -B summary.py "$REBUILT"
python3 -B checkdot.py "$SMV" "$DOT" "$REBUILT" > "$REBUILT/dot-replay.txt"
python3 -B signal_probe.py "$SMV" "$REBUILT" --all
python3 -B verify_signals.py "$DOT" "$REBUILT" --all
