"""Unpack, hash, compare and check the R5 distribution. No benchmark dispatch."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import zipfile


def require(v,*reason):
    if not v: raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def manifest(data):
    result={}
    for line in data.decode().splitlines():
        h,k=line.split("  ",1)
        require(k not in result and len(h)==64,k)
        result[k]=h
    return result


def run(*args,cwd=None):
    subprocess.run([sys.executable,"-B",*map(str,args)],cwd=cwd,check=True)


def extract(src,out):
    out.mkdir(parents=True)
    index=read(src/"MANIFEST.json")
    hashes=manifest((src/"SHA256SUMS").read_bytes())
    require(set(hashes)==set(index["archives"])|{"MANIFEST.json"} and len(hashes)==7,"volumes")
    require(sha((src/"MANIFEST.json").read_bytes())==hashes["MANIFEST.json"],"index")
    members=0
    for name,info in sorted(index["archives"].items()):
        archive=src/name
        require(archive.name==name and not archive.is_symlink(),name)
        require(sha(archive.read_bytes())==hashes[name]==info["sha256"] and archive.stat().st_size==info["bytes"],name)
        label=name.removeprefix("MacroATLAS-round5-").removesuffix(".zip")
        top={"changes":"round5-changes","source":"MacroATLAS-new"}.get(label,"round5-evidence")
        path=f"{top}/MANIFEST-{label}.sha256"
        with zipfile.ZipFile(archive) as z:
            items=manifest(z.read(path))
            require(len(z.infolist())==len(items)+1==info["files"],name)
            for item in z.infolist():
                k=item.filename
                parts=PurePosixPath(k)
                f=out/k
                require(not parts.is_absolute() and ".." not in parts.parts and "\\" not in k and ":" not in k and
                        k.startswith(top+"/") and not f.exists() and stat.S_ISREG(item.external_attr>>16),k)
                f.parent.mkdir(parents=True,exist_ok=True)
                data=z.read(item)
                if k!=path:require(sha(data)==items.pop(k.split("/",1)[1]),k)
                f.write_bytes(data)
                if item.external_attr>>16 & 0o111: f.chmod(0o755)
                members+=1
            require(not items,name)
        print(name,info["files"],"entries checked",flush=True)
    print("unique extracted files",members,flush=True)
    return index


def source_check(index,out,gitbase):
    root=out/"MacroATLAS-new"
    bundle=out/"round5-changes"
    ev=out/"round5-evidence"
    j=ev/index["joint"]
    clean=ev/"clean05/proof"
    pub=read(bundle/"published.json")
    app=read(bundle/"application.json")
    require(app==read(ev/"clean05/application.json") and app["head"]==index["implementation"]==pub["measuredRevision"],"application")
    require(index["documentRevision"]==pub["documentRevision"] and app["base"]==index["baseline"],"base")
    before=read(j/"before.json")
    require(before==read(j/"after.json") and before["head"]==app["head"],"revision")
    require(sha((j/"before.json").read_bytes())==index["sourceManifestSHA256"],"manifest hash")
    require(sha((bundle/"MacroATLAS-round5.patch").read_bytes())==index["patchSHA256"]==app["patchSHA256"],"patch")
    require(len(before["source"])==app["measured"]==index["measured"],"coverage")
    expected=read(bundle/"source-files.json")
    for f,h in expected.items(): require(sha((root/f).read_bytes())==h,f)
    for audit in (before["source"],app["files"],read(root/"spec/round5/checked-paths.json"),pub["allChanges"]):
        for f,h in audit.items(): require(expected[f]==h,f)
    for f,h in pub["allChanges"].items(): require(sha((bundle/"changed"/f).read_bytes())==h,f)
    for f,h in before["kit"].items(): require(sha((ev/"kit"/f).read_bytes())==h,f)
    print("source",len(expected),"measured",app["measured"],"changed",len(app["files"]),
          "documents and checks",len(pub["additions"]),"kit",len(before["kit"]),flush=True)
    if gitbase:
        # Construct two independent base directories. The optional zip comes
        # from git archive at the pinned base, excluding historical artifacts.
        for patch,paths in [("MacroATLAS-round5.patch",before["source"]),("through-paper.patch",expected)]:
            fresh=out/("applied-"+patch)
            with zipfile.ZipFile(gitbase) as z:
                require(z.comment.decode()==index["baseline"],"git archive revision")
                for n in z.namelist():
                    if not n.startswith("artifacts/"): z.extract(n,fresh)
            for check in (["--check"],[]):
                subprocess.run(["git","-c","core.autocrlf=false","apply","--whitespace=nowarn",*check,str(bundle/patch)],
                               cwd=fresh,check=True)
            for f,h in paths.items(): require(sha((fresh/f).read_bytes())==h,f)
            print(patch,len(paths),"hashes checked on separate base")
    return root,ev,j,clean


def check_additional(src,kit,cases,certificate,where):
    entries=certificate.lines(src/"verified.jsonl")
    proof=read(src/"summary.json")
    count=0
    models=set()
    for r in entries:
        d=src/r["evidencePath"]
        request=next(kit.glob("*/cases/"+r["caseId"]+".json"))
        report=certificate.verify(request,d,True,config=r["configuration"])
        count+=report["calls"]
        require(report["proofLevel"]=="source-enumerated" and report["models"]==r["checked"]["models"],r["tag"])
        models.update(p.relative_to(src).as_posix() for p in d.rglob("*") if p.suffix in (".als",".smt2"))
        cases[r["tag"]]=r
    replays=certificate.lines(src/"replay.jsonl")
    for a,b in zip(replays[::2],replays[1::2],strict=True):
        require(a["event"]=="start" and b["event"]=="end" and a["file"]==b["file"] and
                a["sha"]==sha((src/a["file"]).read_bytes()) and b["expected"]==b["status"],a)
        models.remove(a["file"])
    require(not models and len(entries)==proof["additional"] and count==proof["actualCalls"] and
            len(replays)==2*proof["models"]==2*proof["replayed"],"extra")
    seen=0
    for k,item in read(kit/"expected-release.json").items():
        if item["status"]=="INVALID_INPUT":continue
        for b,wanted in item["prefix_optima_by_reachable_b"].items():
            for en in ("macro","atlas-b","smt","tiny"):
                got=cases[f"{k}-{en}-b{b}"]
                require(got["objective"]==wanted and got["configuration"]["b"]==int(b) and
                        got["status"]==("UNSAT" if wanted is None else "OPTIMAL"),k,b,en)
                seen+=1
    require(seen==proof["coverage"],"numeric coverage")
    print(where,proof,flush=True)

def evidence(root,ev,j,c,out):
    kit=ev/"kit"
    recheck=root/"spec/round5/recheck"
    run(recheck/"ledger.py",j,c,out/"ledger.json")
    saved=read(root/"acceptance-round5.json")
    require(read(out/"ledger.json")==saved["ledger"],"submitted counts")
    run(recheck/"independent.py",root,kit,j,out/"independent")
    for f in (ev/"independent05").glob("*.json"):
        require(read(f)==read(out/"independent"/f.name),f)
    sys.path[:0]=[str(root/"scripts"),str(root/"method")]
    from audit5 import attacks,certificate
    for folder,extra in [(j,"prefixes05"),(c,"clean-prefixes05")]:
        rows={r["tag"]:r for r in certificate.lines(folder/"release/verified.jsonl")}
        check_additional(ev/extra,kit,rows,certificate,extra)
    links={}
    for task in read(j/"release/schedule.json"):
        key=task["tag"]
        f=j/"release/inputs"/task["case"]
        if not f.exists(): f=next(kit.glob("*/cases/"+task["case"]))
        links[key]=(f,j/"release/run"/key,task["config"])
    actual=attacks.attack(out/"attacks",links)
    require(actual==read(j/"release/mutations/rejections.json"),"release attacks")
    print("release mutations rejected",len(actual),flush=True)
    # No JVM, solver, production module or producer path for the detached pass.
    d=j/"previous"
    iso=out/"isolated"
    iso.mkdir()
    for name in ("verify_source_certificate.py","round4_attacks.py"):
        shutil.copyfile(root/"scripts"/name,iso/name)
    run("-I","-c","import sys,runpy;sys.path.insert(0,'.');runpy.run_path('round4_attacks.py',run_name='__main__')",out/"old-attacks",d/"study/run",d/"r4/run",d/"legacy/new",cwd=iso)
    require(set(read(out/"old-attacks/attacks.json"))==set(read(d/"attacks/attacks.json")),"old attacks")
    command=r"""
import sys
from pathlib import Path
from functools import lru_cache
sys.path.insert(0,str(Path.cwd()))
import verify_source_certificate as v
d=Path(sys.argv[1])
total=0
@lru_cache(8)
def graphs(request,raw):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        req=Path(td)/'request.json'
        req.write_bytes(request)
        return list(v.Source(req,raw).enumerate())
for k,item in v.read(d/'certificates/records.json').items():
    if not item.get('sourceTransformation'):continue
    folder=d/k
    req=folder/'request.json'
    raw=(folder/'input.trace').read_bytes()
    v.same((v.sha(req.read_bytes()),v.sha(raw)),(item['request'],item['trace']),k)
    got=v.verify(req,folder,payload=raw,pool=graphs(req.read_bytes(),raw))
    for key,value in got.items():v.same(value,item[key],k)
    total+=1
v.same(total,v.read(d/'certificates/summary.json')['totals']['sourceTransformation'],'coverage')
print('L4 detached finite proofs rechecked',total)
"""
    run("-I","-c",command,d,cwd=iso)


if __name__=="__main__":
    if len(sys.argv) not in (2,3):
        raise SystemExit("verify_exports.py NEW-OUTPUT [BASE-GIT-ARCHIVE.zip]")
    out=Path(sys.argv[1]).resolve()
    src=Path(__file__).resolve().parent
    idx=extract(src,out)
    root,ev,j,c=source_check(idx,out,sys.argv[2] if len(sys.argv)>2 else None)
    evidence(root,ev,j,c,out)
    print("Verified published archive members, certificates, model journals, numeric ceilings and attacks.")
