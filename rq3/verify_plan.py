"""Check the preregistered RQ3 manifest. Standard library only, reads files only.
No imports of study code, no solvers, no repository checkout or network.
"""
import argparse
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parent
P = ROOT / "plan"
PINNED = {
    "pins.json": "c9764608a7b9d59232dbfea6b95b454930af6d0ea715924eddaebf5b3f2d4285",
    "rq2-machine.json": "10fda6c9a082ce422261acb1287be62c05ae5376d7fb0c35d27940bdc4404c40",
    "slots.csv": "e84ff8b4d27bae32cca19739f5c07261f6b1ac23dfde4c91f54f692dd495f9f4",
    "tasks.csv": "606cc41d56c7cf38c110aed1f61702db1c1e3a9b20843bdf625d3efa31b7cc5f",
}
ARMS = ("BASE", "A_ONLY", "FULL")
ORDER = ((0,1,2),(1,2,0),(2,0,1),(0,2,1),(2,1,0),(1,0,2))
def need(ok, reason):
    if not ok:
        raise SystemExit("FAIL " + str(reason))
def sha(b):
    return hashlib.sha256(b).hexdigest()
def blob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\x00"+b).hexdigest()
def readcsv(path):
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--source", type=Path, help="unmodified SRC checkout root")
    a.add_argument("--rq12", type=Path, help="R12 checkout root containing rq12/")
    a.add_argument("--traces", type=Path, help="original root containing 5to10Traces/, robot/, ...")
    g = a.parse_args()
    for n, h in PINNED.items():
        need(sha((P/n).read_bytes()) == h, n)
    pins = json.loads((P/"pins.json").read_bytes())
    rows = readcsv(P/"tasks.csv")
    slots = readcsv(P/"slots.csv")
    need(len(rows)==623 and len(slots)==1869, "sizes")
    need([r["task_id"] for r in rows]==[f"T{i:04d}" for i in range(1,624)], "task ids")
    need(len({r["relative_path"] for r in rows})==623, "paths")
    need(len({r["git_blob"] for r in rows})==621, "blob count")
    need(Counter(r["track"] for r in rows)==dict(plain=485, constrained=138), "tracks")
    need(Counter(r["objective"] for r in rows)==dict(minE=603, maxR_minE=20), "objectives")
    for r in rows:
        p=PurePosixPath(r["relative_path"])
        need(not p.is_absolute() and ".." not in p.parts and p.suffix==".trace", p)
        need(re.fullmatch(r'[0-9a-f]{64}',r["original_sha256"]), p)
        if g.traces:
            b=(g.traces/p).read_bytes()
            need(len(b)==int(r["bytes"]) and sha(b)==r["original_sha256"] and blob(b)==r["git_blob"], p)
    def key(t):
        return (sha(("RQ3/v1/"+t["relative_path"]).encode("ascii")),t["task_id"])
    count=Counter()
    hist=Counter()
    for i,t in enumerate(sorted(rows,key=key),1):
        track=t["track"]
        rot=count[track]%6
        count[track]+=1
        for pos,index in enumerate(ORDER[rot],1):
            k=(i-1)*3+pos
            arm=ARMS[index]
            expected=dict(slot_id=f"R3-{k:04d}",block=str(i),within=str(pos),rotation=str(rot),
                          task_id=t["task_id"],track=track,arm=arm,tool="M",timeout_ms="180000",
                          original_sha256=t["original_sha256"])
            need(slots[k-1]==expected, f"slot {k}")
            hist[track,arm,pos]+=1
    for track in ("plain","constrained"):
        for arm in ARMS:
            v=[hist[track,arm,j] for j in (1,2,3)]
            need(max(v)-min(v)<=1 and sum(v)==count[track],"position balance")
    machine=(P/"rq2-machine.json").read_bytes()
    m=json.loads(machine)
    need(m["deadline_ns"]==180000000000 and m["vcpus"]==4 and m["allocated_MiB"]==8192, "RQ2 machine")
    hits=0
    for item in pins["pinned_blobs"]:
        base=getattr(g,item["tree"])
        if item["path"]=="rq12/protocol/machine.json":
            need(blob(machine)==item["git_blob"], "machine blob")
        if base:
            file=base/item["path"]
            need(blob(file.read_bytes())==item["git_blob"], str(file))
            hits+=1
    if g.source:
        need(sha((g.source/"lib/AlloyMax-1.0.3.jar").read_bytes())==pins["jar_sha256"],"jar")
    if g.rq12:
        original=g.rq12/"rq12/plan/tasks.csv"
        need(sha(original.read_bytes())==pins["rq12_original_csv_sha256"], "RQ12 original plan")
        need(rows==[{k:r[k] for k in rows[0]} for r in readcsv(original)],"RQ12 projection")
    print("PLAN_OK 623 paths, 621 blobs, 485 plain + 138 constrained, 1869 slots, balanced")
    print("optional checks",dict(source=bool(g.source),rq12=bool(g.rq12),files_checked=hits,
                                trace_files_checked=(623 if g.traces else 0)))
    print("This checks input files only. No experiment ran.")
if __name__=="__main__":
    main()
