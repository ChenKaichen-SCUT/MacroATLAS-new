#!/usr/bin/env python3
"""One source revision, five constrained matrices. Never dispatch benchmark tasks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from audit5.model import ROOT, read, same
from audit5.source import check,sha
from audit5 import joint, inventory
from release.search import append,dump
from validate_round3 import GIT,PY,binaries
import verify_source_certificate as l4

PROFILE="correctness-constrained"
BASE="137287101a9e0a77581067509cf84cad17229735"
ORIGINAL="e0cd7f88b309126421103d858617a0042138e39c"


def git(*args,repo=ROOT):
    return subprocess.check_output([*GIT,*args],cwd=repo).decode().strip()


def identity(a):
    check(not git("status","--porcelain","-uall"),"commit clean snapshot first")
    kit=a.reference_kit
    atl=a.atlas_root
    same(git("rev-parse","HEAD",repo=atl),ORIGINAL,"upstream")
    upstream={}
    # Windows checkout CRLF is harmless. Verify source against the actual Git objects.
    for line in git("ls-tree","-r",ORIGINAL,"src","lib",repo=atl).splitlines():
        meta,name=line.split("\t")
        blob=meta.split()[-1]
        data=(atl/name).read_bytes()
        if b"\0" not in data and hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=blob:
            data=data.replace(b"\r\n",b"\n")
        same(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest(),blob,name)
        upstream[name]=blob
    same(sorted(p.relative_to(atl).as_posix() for p in (atl/"src").rglob("*.kt")),
         sorted(n for n in upstream if n.endswith(".kt")),"native source")
    frozen={}
    for line in (kit/"SHA256SUMS").read_text().splitlines():
        wanted,path=line.split("  ",1)
        file=kit/path
        check(not file.is_symlink() and file.resolve().is_relative_to(kit),"source redirection")
        same(sha(file.read_bytes()),wanted,path)
        frozen[path]=wanted
    for name in ("scripts/verify_source_certificate.py","lib/AlloyMax-1.0.3.jar"):
        same(sha((a.r4_root/name).read_bytes()),sha(subprocess.check_output([*GIT,"show",BASE+":"+name],cwd=ROOT)),name)
    paths=["scripts","method","baselines","spec/round5","lib","pom.xml","theory","datasets"]
    tree={n:sha((ROOT/n).read_bytes()) for n in git("ls-files","--",*paths).splitlines()}
    ancestry=[]
    for k in ("S0","S1","S2","S3","S4","S5"):
        path="spec/round5/stages/"+k+".json"
        row=read(ROOT/path)
        rev=git("log","--diff-filter=A","--format=%H","--",path).splitlines()[-1]
        same(git("rev-parse",rev+"^"),row["parent"],k)
        git("merge-base","--is-ancestor",ancestry[-1]["commit"] if ancestry else BASE,rev)
        if k<="S4":
            same(git("diff","--name-only",BASE,rev,"--","method","baselines","lib","pom.xml"),"",k)
        ancestry.append(dict(commit=rev,**row))
    return dict(head=git("rev-parse","HEAD"),source=tree,ancestry=ancestry,kit=frozen,upstream=upstream)


def l4_attribution(out):
    old=out/"previous"
    validation=read(old/"joint.json")
    summary=validation["audit"]
    same([summary["calls"][k] for k in ("legacy/v1","legacy/r2","legacy/new","r4/run")],
         [241,327,370,385],"external matrices")
    # The first pass is a detached source audit. Reconstruct every command
    # from the authoritative inputs in a separate checkout-based pass, also
    # covering the six CLI routes that do not write a request sidecar.
    secondary=out/"attribution"
    same(read(secondary/"summary.json"),summary,"two-pass statistics")
    same(read(secondary/"refutations.json"),read(old/"certificates/refutations.json"),"prior counterexamples")
    first=read(old/"certificates/records.json")
    second=read(secondary/"records.json")
    same(sorted(first),sorted(second),"legacy coverage")
    records={}
    for tag,entry in first.items():
        if entry.get("sourceTransformation"):
            same(entry["modelAttribution"],"unverified-detached",tag)
            entry=dict(entry,modelAttribution="reconstructed")
            records[tag]=second[tag]
        same(entry,second[tag],tag)
    same(len(records),summary["totals"]["sourceTransformation"],"legacy attribution")
    dump(out/"recompiled.json",records)
    # Apply the S0 attacks to this run, then re-sign the manifest.
    forged={}
    for eng in ("macro","atlas-b","smt"):
        d=old/"r4/run"/f"A01-{eng}-full-off"
        for q in [False,True]:
            k=eng+("-false" if q else "-true")
            dst=out/"legacy-attacks"/k
            shutil.copytree(d,dst)
            proof=read(dst/"source-proof.json")
            changed=0
            for n in proof["files"]:
                f=dst/n
                if f.suffix==".als":
                    s="fact Inserted { "+("no" if q else "some")+" univ }\n"+f.read_text()
                elif f.suffix==".smt2":
                    s=f.read_text().replace("(check-sat)",f"(assert {str(not q).lower()})\n(check-sat)")
                else: continue
                changed+=1
                f.write_bytes(s.encode())
                proof["files"][n]=sha(f.read_bytes())
            check(changed>0,"attack target")
            dump(dst/"source-proof.json",proof)
            try:
                l4.verify(dst/"request.json",dst,True,(dst/"input.trace").read_bytes())
            except l4.Reject as err:
                forged[k]=str(err)
            else:
                raise ValueError("L4 accepted "+k)
    dump(out/"legacy-attacks/results.json",forged)
    return dict(configurations=validation["configurationChecks"],recompiled=len(records),rejected=len(forged),
                audit=summary["totals"],outcomes=summary["status"],mutations=validation["mutations"])


def execute(a):
    out=a.output
    kit=a.reference_kit
    check(__debug__ and not any(out.is_relative_to(k) for k in (ROOT,kit,a.r4_root,a.atlas_root,a.v1,a.r2,a.r3,a.r4)),"output")
    out.mkdir(parents=True)
    first=identity(a)
    dump(out/"before.json",first)
    def step(k,argv,cwd=ROOT):
        log=out/(k+".log")
        cmd=[str(s) for s in argv]
        append(out/"commands.jsonl",dict(command=cmd,cwd=str(cwd),log=log.name,event="START"))
        with log.open("wb") as stream:
            cp=subprocess.run(cmd,cwd=cwd,stdout=stream,stderr=subprocess.STDOUT)
        append(out/"commands.jsonl",dict(log=log.name,exit=cp.returncode,event="END"))
        print(k,cp.returncode,flush=True)
        cp.check_returncode()
        return log
    step("version",[a.python312,"-B","-c","import sys; print(sys.version); assert sys.version_info[:2]==(3,12)"])
    step("static",[a.python312,"-B","replay.py","--static"],kit)
    step("external",[a.python312,"-B","replay.py","--r4",a.r4_root,"--original",ROOT/"datasets/original"],kit)
    def old():
        step("previous",[*PY,"scripts/validate_round4.py","--profile",PROFILE,"--v1",a.v1,"--r2",a.r2,"--r3",a.r3,
             "--kit",a.r4,"--before",a.before,"--baseline",a.baseline,"--output",out/"previous"])
        step("attribution",[*PY,"scripts/round4_audit.py",out/"previous",out/"attribution",
                            a.before,a.v1,a.r2,a.r3,a.r4,a.baseline])
        return l4_attribution(out)
    def native():
        b=out/"java"
        b.mkdir()
        base=ROOT/"spec/round5/baseline"
        cp=os.pathsep.join([str(b),str(a.atlas_root/"lib/AlloyMax-1.0.3.jar"),
                            (ROOT/"target/runtime-classpath.txt").read_text().strip()])
        compiler=os.environ.get("KCP") or os.pathsep.join(map(str,sorted(
                     (Path.home()/".m2/repository/org/jetbrains").rglob("*.jar"))))
        step("native-build",["java","-cp",compiler,"org.jetbrains.kotlin.cli.jvm.K2JVMCompiler","-no-reflect",
                            "-no-stdlib","-cp",cp,"-d",b,a.atlas_root/"src/main/kotlin"])
        step("probe-build",["javac","-cp",cp,"-d",b,base/"Native.java"])
        command=["java","-cp",cp,"edu.mit.csail.sdg.translator.Native"]
        logs=step("native",command+[out/"native",*sorted(kit.glob("*/cases/*.trace"))])
        step("edge",command+[out/"edge",*sorted((base/"edge").glob("*.trace"))])
        step("grades",["java","-cp",cp,base/"Grades.java"])
        def seq(p):
            with p.open() as stream:
                return sorted(tuple(r[k] for k in ("name","request","phase","effective","result"))
                              for r in csv.DictReader(stream,delimiter="\t"))
        same(seq(logs),seq(base/"native.tsv"),"native CLI")
        step("independent",[*PY,"scripts/audit5/reference.py",kit,logs,out/"independent.json"])
        same(read(out/"independent.json"),read(ROOT/"spec/round5/independent.json"),"pinned enumeration")
        return len(seq(logs))
    def migration():
        rows={}
        folder=out/"migration"
        folder.mkdir()
        for k,gold in [("K0",None),("M0",[0,2]),("M1",[1,2]),("G0",[5])]:
            req=kit/"frozen13/cases"/(k+".json")
            for eng in joint.ENGINES:
                tag=k+"-"+eng
                d=folder/tag
                step("l4-"+tag,[*PY,"scripts/solve_extensions.py","--semantics","l4","--engine",eng,
                     "--search","full","--request",req,"--output",d])
                r=read(d/"result.json")
                same([r["semantics"],r["status"],r["objective"]],["l4","OPTIMAL" if gold else "INVALID_INPUT",gold],tag)
                rows[tag]=l4.verify(req,d,True)
        dump(out/"migration.json",rows)
        step("migration-replay",[*PY,"scripts/round3_replay.py",out/"migration-replay",a.r4,folder])
        return len(rows)
    report=dict(head=first["head"],formalDispatch=0,plainDispatch=0,originalsDispatched=0)
    with ThreadPoolExecutor(4) as tasks:
        first4=tasks.submit(old)
        inventory5=tasks.submit(inventory.inventory,kit,out/"inventory")
        while not (out/"previous/runtime-before.json").exists():
            if first4.done():
                first4.result()
                raise ValueError("no runtime")
            time.sleep(2)
        before=binaries()
        tasks5={"original":first4,"inventory":inventory5,"native":tasks.submit(native),
                "release":tasks.submit(joint.suite,kit,out/"release"),"migration":tasks.submit(migration)}
        failures={}
        for k,t in reversed(list(tasks5.items())):
            try:
                report[k]=t.result()
            except Exception:
                import traceback
                failures[k]=traceback.format_exc()
                print(failures[k],flush=True)
        check(not failures,failures)
    end=identity(a)
    dump(out/"after.json",end)
    same(first,end,"source drift")
    same(before,binaries(),"dependency drift")
    same(before,read(out/"previous/runtime-before.json"),"runtime drift")
    dump(out/"joint.json",report)
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--profile",required=True,choices=[PROFILE])
    for k in ("reference-kit","atlas-root","r4-root","v1","r2","r3","r4","output"):
        cli.add_argument("--"+k,required=True,type=lambda s:Path(s).resolve())
    cli.add_argument("--before",type=Path)
    cli.add_argument("--baseline",type=Path)
    cli.add_argument("--python312",default=os.environ.get("PYTHON312","python3.12"))
    args=cli.parse_args()
    args.before=(args.before or args.v1.parents[2]).resolve()
    args.baseline=(args.baseline or args.r4.parents[1]/"before").resolve()
    execute(args)
