#!/usr/bin/env python3
"""Static manifest verification only. No solver imports, no executions, no writes."""
import argparse
from pathlib import Path, PurePosixPath
from collections import Counter, defaultdict
import csv
import hashlib
import json
import re
import io

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "plan"
FAMILIES = {
    "5to10Traces": (190, ""), "baseTest": (42, ""),
    "disjunctedExistence": (29, ""), "equal": (42, ""),
    "increasingNumVariables": (56, ""), "moreDetailedTest": (126, ""),
    "P-live": (15, "G(->(?1,F(?2)))"), "P-safe": (15, "G(?1)"),
    "Voting": (10, "G(?1)"), "RA": (10, "?1"), "RR": (10, "?1"),
    "Weak-A": (39, "G(->(?1,?2))"), "Weak-C": (39, "G(->(?1,?2))")
}

def require(ok, label):
    if not ok:
        raise ValueError(label)

def read(name):
    with (PLAN / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def blob_id(b):
    return hashlib.sha1(("blob %d\0" % len(b)).encode("ascii") + b).hexdigest()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def safe(root, rel):
    require(not PurePosixPath(rel).is_absolute() and ".." not in PurePosixPath(rel).parts, rel)
    p = (root / rel).resolve()
    require(root.resolve() in p.parents, "outside root: " + rel)
    return p

def check(atlas=None, macro=None):
    ts, rs, qs = map(read, ("tasks.csv", "slots.csv", "rq1.csv"))
    src = json.loads((PLAN/"sources.json").read_text(encoding="utf-8"))
    require((len(ts), len(rs), len(qs)) == (623, 2007, 623), "plan sizes")
    require(len({r["relative_path"] for r in ts}) == 623, "paths")
    require(len({r["git_blob"] for r in ts}) == 621, "distinct original blobs")
    require(Counter(t["family"] for t in ts) == Counter({k:v[0] for k,v in FAMILIES.items()}), "families")
    sources = {s["path"]:s for s in src["sketch_sources"]}
    observed = defaultdict(Counter)
    for i,t in enumerate(ts,1):
        key = t["task_id"]
        f = t["family"]
        rel = t["relative_path"]
        require(key == "T%04d" % i and rel.endswith(".trace"), key)
        require(re.fullmatch(r"[0-9a-f]{40}", t["git_blob"]) and
                re.fullmatch(r"[0-9a-f]{64}", t["original_sha256"]) and int(t["bytes"])>0, key)
        require(t["objective"] == ("maxR_minE" if f in ("RA","RR") else "minE"), key)
        sk=FAMILIES[f][1]
        require(t["sketch"] == sk and t["track"] == ("constrained" if sk else "plain"), key)
        if sk:
            p=t["sketch_source"]
            require(p in sources and sources[p]["blob"]==t["sketch_source_blob"], key)
            observed[p][(PurePosixPath(rel).name,sk)] += 1
        else:
            require(not t["sketch_source"] and not t["sketch_source_blob"], key)
        for r,sub in ((atlas,"benchmark"),(macro,"datasets/original")):
            if r is None:
                continue
            b=safe(r/sub, rel).read_bytes()
            require(int(t["bytes"])==len(b) and sha(b)==t["original_sha256"] and
                    blob_id(b)==t["git_blob"], "input mismatch %s %s" % (r,key))
    require(set(observed)==set(sources),"four source tables")
    for p,s in sources.items():
        require(sum(observed[p].values())==s["rows"],p)
        if atlas is not None:
            b=safe(atlas,p).read_bytes()
            require(blob_id(b)==s["blob"],"sketch source differs "+p)
            rows=csv.reader(io.StringIO(b.decode("utf-8-sig")))
            # Only the filename and sketch matter. Preserve duplicate Peterson rows.
            require(Counter((r[0],r[1]) for r in rows if r)==observed[p],"sketch mismatch "+p)
    order=sorted(ts,key=lambda t:sha(("RQ12/v1/"+t["relative_path"]).encode("ascii")))
    n=Counter()
    j=k=0
    for block,t in enumerate(order,1):
        tr=t["track"]
        group="MAFS" if tr=="constrained" else "MAF"
        shift=n[tr] % len(group)
        n[tr]+=1
        for pos,tool in enumerate(group[shift:]+group[:shift],1):
            s=rs[j]
            j+=1
            require(s==dict(slot_id="L%04d"%j,block=str(block),position=str(pos),
                            task_id=t["task_id"],track=tr,tool=tool,timeout_s="180",
                            original_sha256=t["original_sha256"]), "slot %d"%j)
            if tool=="M":
                q=qs[k]
                k+=1
                require(q==dict(check_id="Q"+t["task_id"][1:], task_id=t["task_id"],
                                m_slot=s["slot_id"], objective=t["objective"],max_budget_s="180",
                                original_sha256=t["original_sha256"]), "check %d"%k)
    require(n==Counter(plain=485, constrained=138) and (j,k)==(2007,623), "totals")
    return ts,rs,qs

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atlas-root",type=Path)
    parser.add_argument("--macro-root",type=Path)
    a=parser.parse_args()
    ts,rs,qs=check(a.atlas_root,a.macro_root)
    print("PLAN OK | 623 paths | 485 plain + 138 constrained | 603 minE + 20 maxR_minE")
    print("2007 planned learning slots | M 623 A 623 F 623 S 138 | 623 RQ1 links")
    print("Original byte checks: ATLAS=%s  MacroATLAS=%s" %
          ("OK (including source sketches)" if a.atlas_root else "NOT REQUESTED",
           "OK" if a.macro_root else "NOT REQUESTED"))
    print("No learner or SMT calls.")
if __name__=="__main__":
    main()
