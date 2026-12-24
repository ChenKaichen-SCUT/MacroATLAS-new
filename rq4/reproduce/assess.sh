#!/bin/bash
# For an already completed guest, run once with a fresh blind directory.
set -euo pipefail
D=$(dirname "$(realpath "$0")")
grep -F 'ALL_DONE 45' vm/official.serial
test ! -e blind
env/bin/python -B "$D/provenance.py"
env/bin/python -B "$D/delivery.py"
bash "$D/guest.sh" evaluation
env/bin/python -B "$D/reports.py"
env/bin/python -B "$D/../protocol/summarize_pairs.py" out/protocol/schedule.csv out/reports/results.csv >pairs-kit.json
env/bin/python -B "$D/replay.py"
env/bin/python -B -c "import json;assert json.load(open('pairs-kit.json'))==json.load(open('out/reports/pairs.json'))"
