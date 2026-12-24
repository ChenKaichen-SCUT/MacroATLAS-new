#!/bin/bash
# Provide a micromamba executable on PATH. Use a new work directory.
set -euo pipefail
D=$(dirname "$(realpath "$0")")
python3 - "$D/../protocol/conda.json" > explicit.txt <<'PY'
from pathlib import Path
import json,sys
print('@EXPLICIT')
for x in json.loads(Path(sys.argv[1]).read_text()):
    print(x['url']+'#'+x['sha256'])
PY
if [ -n "${ENV_CACHE:-}" ];then
 cp -a "$ENV_CACHE" env
else
MAMBA_ROOT_PREFIX=$PWD/mm micromamba create -y -p "$PWD/env" --file explicit.txt
env/bin/python -m pip install -r "$D/../protocol/pip.txt"
fi
env/bin/python -B -c "import spot,z3;print(spot.version(),z3.get_version_string())"
