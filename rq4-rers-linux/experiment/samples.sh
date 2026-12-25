set -euo pipefail
if [[ ! -e prereg/arms.sha256 ]];then
 python3 -B experiment/sample.py
 python3 -B experiment/sample_audit.py
 sha256sum sampling/*.json > prereg/arms.sha256
fi
sha256sum --quiet -c prereg/arms.sha256
test "$(wc -l <prereg/arms.sha256)" -eq 253
python3 -B experiment/holdout.py
if [[ ! -e prereg/probes.sha256 ]];then
 python3 -B experiment/residual.py
 sha256sum private/residual/*.json >prereg/probes.sha256
fi
sha256sum --quiet -c prereg/probes.sha256
test "$(wc -l <prereg/probes.sha256)" -eq 248
