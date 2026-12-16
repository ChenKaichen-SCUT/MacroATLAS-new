"""Apply the public change against the immutable base and compare every measured path."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ev=Path(__file__).resolve().parent
repo=ev.parent/"implementation"
base="137287101a9e0a77581067509cf84cad17229735"
stage=ev/sys.argv[1]
joint=ev/sys.argv[2]
stage.mkdir()
def git(*argv,cwd=repo):
    print("git",*argv,flush=True)
    return subprocess.check_output(["git","-c","core.autocrlf=false","-c","core.filemode=false",*map(str,argv)],cwd=cwd)
def need(ok,why):
    if not ok:raise ValueError(why)
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
head=git("rev-parse","HEAD").decode().strip()
need(head==json.loads((joint/"before.json").read_bytes())["head"],"head")
need(not git("status","--porcelain"),"workspace")
files=git("diff","--name-only","-z",base,head).decode().strip("\0").split("\0")
need(all(not f.startswith(("artifacts/","datasets/","results/","baselines/atlas/","paper-round3/","paper-round2/")) for f in files),"protected")
git("diff","--check",base,head)
patch=stage/"MacroATLAS-round5.patch"
patch.write_bytes(git("diff","--binary","--full-index",base,head))
(stage/"changes.txt").write_bytes(git("diff","--stat",base,head))
(stage/"history.txt").write_bytes(git("log","--reverse","--format=%H %P %cI %s",base+".."+head))
old=ev/"base.zip"
if not old.is_file():
    git("archive","--format=zip","--output="+str(old),base)
clean=stage/"clean"
with zipfile.ZipFile(old) as z:
    for n in z.namelist():
        if not n.endswith("/") and not n.startswith("artifacts/"):
            z.extract(n,clean)
git("apply","--check",patch.resolve(),cwd=clean)
git("apply",patch.resolve(),cwd=clean)
paths=json.loads((joint/"before.json").read_bytes())["source"]
for f,h in paths.items():
    need(digest(clean/f)==h==digest(repo/f),f)
for f in files:
    need(digest(clean/f)==digest(repo/f),f)
result=dict(base=base,head=head,measured=len(paths),patchSHA256=digest(patch),checked=True,applied=True,
            files={n:digest(clean/n) for n in files})
(stage/"application.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
print("verified",len(files),len(paths))
