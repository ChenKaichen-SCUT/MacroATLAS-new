#!/usr/bin/env python3
"""Build a checked original-input plan. This entry point has no solver worker."""
import argparse
import csv
import re
import tempfile
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'baselines/oracle'))
MANIFESTS={'original':'benchmark/manifest.csv','benchmark':'benchmark/manifest.csv','small':'small/manifest.csv',
           'unary':'unary/manifest.csv','binary':'discussion/binary_manifest.csv',
           'profile':'discussion/profile_manifest.csv'}
NAMES={'atlas-b':'ATLAS-B','macro':'MacroATLAS'}


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+'\n')


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def execute(command,directory,timeout):
    directory.mkdir(parents=True,exist_ok=True)
    with (directory/'stdout.txt').open('w') as out, (directory/'stderr.txt').open('w') as err:
        start=time.monotonic()
        p=subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err,start_new_session=True)
        try:
            code=p.wait(timeout=timeout); status='OK' if code==0 else 'ERROR'
        except subprocess.TimeoutExpired:
            status='TIMEOUT'
        finally:
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            p.wait()
    return status,time.monotonic()-start



MANIFEST_SHA = "f26c3e3910b3640f911fcbb935915b54d5a303f5f79d37f76276d5a9f5b469e2"
FIELDS = ("task", "family", "category", "B", "original_sha256")
CATEGORIES = {"required", "repair", "nnf_template", "weakening_b2", "weakening_b3"}


def candidates():
    raw = (ROOT/"datasets/benchmark/manifest.csv").read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise ValueError("Unreviewed source manifest")
    rows = [r for r in csv.DictReader(raw.decode().splitlines()) if r["category"] in CATEGORIES]
    return {r["task"]: {k:r[k] for k in FIELDS} for r in rows}


def prepare(row, approved, original):
    from extension_spec import Spec
    name = row["task"]
    if Path(name).is_absolute() or ".." in Path(name).parts or "\\" in name:
        raise ValueError("Unsafe task path")
    if approved.get(name) != row or row["category"] not in CATEGORIES:
        raise ValueError("Not an approved constrained task")
    path = (original/name).resolve(strict=True)
    if not path.is_relative_to(original.resolve(strict=True)):
        raise ValueError("Outside original tree")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != row["original_sha256"]:
        raise ValueError("Stale input")
    parts = data.decode().split("---",5)
    if len(parts)!=6 or not re.search(r"\bfact\s*\{",re.sub(r"/\*.*?\*/|--[^\n]*|//[^\n]*","",parts[5],flags=re.S)):
        raise ValueError("No constraint program")
    with tempfile.TemporaryDirectory() as folder:
        f = Path(folder)/"request.json"
        f.write_text(json.dumps(dict(schema=1,B=int(row["B"]),trace=str(path))))
        spec = Spec(f)
        if not spec.rules and not spec.old:
            raise ValueError("No structural or repair requirement")
    return dict(row)


def plan(rows, approved, original, *, dispatch=None):
    # Check the whole selection before handing any row to an injected recorder.
    verified = [prepare(row, approved, original) for row in rows]
    if dispatch is not None:
        for row in verified:
            dispatch(row)
    return verified


def main(args):
    if args.suite != "original":
        raise SystemExit("Only original constrained candidates are eligible")
    if args.limit is not None and args.limit<1:
        raise SystemExit("Positive limit required")
    pool = candidates()
    if args.task is not None and args.task not in pool:
        raise SystemExit("No matching constrained task")
    rows = ([pool[args.task]] if args.task else list(pool.values()))[:args.limit]
    out = Path(args.output).resolve()
    if any(out.is_relative_to(ROOT/d) for d in ("results","datasets","artifacts")):
        raise SystemExit("Protected directory")
    out.mkdir(parents=True,exist_ok=False)
    checked, errors = [], []
    for row in rows:
        try:
            checked += plan([row],pool,ROOT/"datasets/original")
        except (OSError,ValueError) as exc:
            errors.append(dict(task=row["task"],reason=str(exc)))
    with (out/"constrained-original.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n")
        w.writeheader()
        w.writerows(checked)
    report=dict(mode="plan",included=len(checked),rejected=errors,dispatched=0)
    save(out/"plan.json",report)
    print(json.dumps(report))
    if errors:
        raise SystemExit(1)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite",choices=MANIFESTS,default="original")
    p.add_argument("--kind",choices=["solving","translation","oracle"],default="solving")
    p.add_argument("--output",required=True)
    p.add_argument("--limit",type=int)
    p.add_argument("--task")
    main(p.parse_args())
