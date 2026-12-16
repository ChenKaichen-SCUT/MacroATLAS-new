cd "$KIT"
for batch in traced extra;do
opts=$(python3 -c 'import json,sys;print(" ".join("--case "+k for k in sorted(set(v["case"] for v in json.load(open(sys.argv[1])).values()))))' "baseline/$batch-graphs.json")
rc=0;python3 -B graphs.py --repo "$REPO" --out "$E/$batch" $opts || rc=$?
test "$rc" = 1
cmp "$E/$batch/comparison.json" "baseline/$batch-graphs.json"
done
date -u
