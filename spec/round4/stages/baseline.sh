date -u; git rev-parse HEAD;java -version; mvn -v;python3 -V;python3 -c 'import z3;print(z3.get_version_string())'
sh scripts/build.sh
cd "$KIT"
sha256sum --quiet -c SHA256SUMS
python3 -B selftest.py
python3 -B matrix.py plan
rc=0
python3 -B matrix.py run --repo "$REPO" --out "$E/before" --jobs 4 || rc=$?
test "$rc" = 1
python3 -B - "$E/before/matrix.json" <<'PY'
import json,sys
from collections import Counter
rows=json.load(open(sys.argv[1]))
s=Counter((r.get("status"),r["ok"]) for r in rows)
print(s)
assert len(rows)==385 and sum(r["ok"] for r in rows)==107
assert s["UNSAT",False]==66 and s["OPTIMAL",False]==26 and s["UNSUPPORTED",False]==186
PY
date -u
