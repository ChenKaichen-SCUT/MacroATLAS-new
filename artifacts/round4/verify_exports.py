"""Recheck the release with the Python standard library in a fresh directory."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
from zipfile import ZipFile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def load(p):
    return json.loads(p.read_bytes())


def check_files(root):
    seen=set()
    for row in (root/"SHA256SUMS").read_text(encoding="utf8").splitlines():
        h,n=row.split("  ",1)
        p=root/n
        require(p.resolve().is_relative_to(root.resolve()) and n not in seen and sha(p.read_bytes())==h,n)
        seen.add(n)
    return seen


def unpack(package,out):
    check_files(package)
    m=load(package/"MANIFEST.json")
    for name,info in m["archives"].items():
        path=package/name
        require(path.stat().st_size==info["bytes"] and sha(path.read_bytes())==info["sha256"],name)
        with ZipFile(path) as z:
            files=z.namelist()
            require(len(files)==len(set(files))==info["files"],"archive member count")
            for n in files:
                p=PurePosixPath(n)
                require(len(p.parts)>1 and not p.is_absolute() and ".." not in p.parts and
                        "\\" not in n and ":" not in n,"unsafe archive path")
            z.extractall(out)
            folder=out/PurePosixPath(files[0]).parts[0]
            expected=check_files(folder)|{"SHA256SUMS"}
            require({folder.name+"/"+n for n in expected}==set(files),"archive inventory")
        print(name,info["files"],"file hashes checked",flush=True)
    return m


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    ap.add_argument("--package",type=Path,default=Path(__file__).resolve().parent)
    args=ap.parse_args()
    out=args.output.resolve()
    out.mkdir(parents=True)
    manifest=unpack(args.package.resolve(),out)
    repo,ev,patch=out/"MacroATLAS-new",out/"round4-evidence",out/"round4-changes"
    joint=ev/manifest["joint"]
    require((joint/"before-source.json").read_bytes()==(joint/"after-source.json").read_bytes(),"source drift")
    require(load(joint/"before-frozen.json")==load(joint/"after-frozen.json"),"archive drift")
    require(load(joint/"runtime-before.json")==load(joint/"runtime-after.json"),"binary drift")
    require(sha((joint/"before-source.json").read_bytes())==manifest["sourceManifestSHA256"],"manifest")
    for f,h in load(joint/"before-source.json").items():
        require(sha((repo/f).read_bytes())==h,f)
    for name,h in load(patch/"application.json")["files"].items():
        require(sha((patch/"changed"/name).read_bytes())==h==sha((repo/name).read_bytes()),name)
    require(sha((patch/"MacroATLAS-round4.patch").read_bytes())==manifest["patchSHA256"],"patch")
    for folder in (ev/"kit/MacroATLAS-round4-kit",ev/"old/kit/MacroATLAS-round3-kit",
                   ev/"old/kit/MacroATLAS-round2-kit",ev/"old/baseline/archive/extension-evidence/kit"):
        for row in (folder/"SHA256SUMS").read_text().splitlines():
            checksum,name=row.split(maxsplit=1)
            p=folder/name.lstrip("*")
            require(p.resolve().is_relative_to(folder) and sha(p.read_bytes())==checksum,str(p))
    # Re-parse the original inputs and the complete recorded search. The
    # isolated process needs no production imports or backend installation.
    old=ev/"old"
    kit=ev/"kit/MacroATLAS-round4-kit"
    isolated=joint/"isolated"
    for program in ("verify_source_certificate.py","round4_attacks.py","round4_audit.py"):
        require((isolated/program).read_bytes()==(repo/"scripts"/program).read_bytes(),program)
    def run(*command):
        subprocess.run([sys.executable,*map(str,command)],check=True,cwd=isolated)
    run("-I","-B","round4_audit.py",joint,out/"certificates",old/"baseline",
        old/"baseline/archive/extension-evidence/kit",old/"kit/MacroATLAS-round2-kit",
        old/"kit/MacroATLAS-round3-kit",kit,ev/"before")
    for name in ("refutations","summary","errors","records"):
        require(load(out/f"certificates/{name}.json")==load(joint/f"certificates/{name}.json"),name)
    run("-B","round4_attacks.py",out/"attacks",joint/"study/run",joint/"r4/run",joint/"legacy/new")
    require(load(out/"attacks/attacks.json")==load(joint/"attacks/attacks.json"),"mutation replay")
    # Verify model bytes against the archived, separate real replay logs.
    checked={}
    for replay in ("legacy/v1-replay","legacy/r2-replay","legacy/new/replay-G","legacy/new/replay-P",
                   "legacy/new/replay-TZ","legacy/aux-replay","r4/replay","study-replay","fault-replay"):
        parent=joint/replay
        stats=load(parent/"summary.json")
        require(not stats["errors"] and stats["exit"]==0,replay)
        decisions=load(parent/"decisions.json")
        require(len(decisions)==stats["total"],replay)
        for row in decisions.values():
            require(row["actual"] in ("SAT","UNSAT") and row["expected"] in (None,row["actual"]),replay)
            require(len(row["sha256"])==64,"digest")
            target=parent.parent
            if replay.endswith(("/v1-replay","/r2-replay")):
                target=target/parent.name.split("-")[0]
            elif "/replay-" in replay:
                target=target/parent.name.split("-")[1]
            elif replay=="r4/replay":
                target=target/"run"
            elif replay=="study-replay":
                target=target/"study/run"
            file=target/row["source"]
            require(file.resolve().is_relative_to(joint) and sha(file.read_bytes())==row["sha256"],str(file))
        checked[replay]=len(decisions)
    report=dict(source=manifest["implementation"],checked=checked,mutations=len(load(out/"attacks/attacks.json")),
                audit=load(out/"certificates/summary.json")["totals"])
    (out/"rechecked.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report))


if __name__=="__main__":
    main()
