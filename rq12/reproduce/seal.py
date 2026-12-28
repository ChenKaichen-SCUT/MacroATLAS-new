"""Run once after static checks, before dispatch. No learning entry points."""
import sys,os,tarfile,time
from pathlib import Path
from hashlib import sha256
root=Path(__file__).resolve().parents[1]
os.chdir(root)
files=sorted(p for p in Path('.').rglob('*') if p.is_file())
manifest=Path('protocol/frozen.sha256')
with manifest.open('xb') as f:
    for p in files:
        assert '__pycache__' not in p.parts and not p.is_symlink()
        f.write((sha256(p.read_bytes()).hexdigest()+'  '+p.as_posix()+'\n').encode())
stage=Path('../stage')
with tarfile.open(stage/'batch.tar','x') as t:
    for p in files+[manifest]:
        info=t.gettarinfo(str(p),arcname=p.as_posix()); info.mode=0o444; info.uid=info.gid=0
        with p.open('rb') as f: t.addfile(info,f)
digest=sha256((stage/'batch.tar').read_bytes()).hexdigest()
with (stage/'batch.sha256').open('xb') as f: f.write((digest+'  batch.tar\n').encode())
print('sealed',len(files),sha256(manifest.read_bytes()).hexdigest(),digest,time.time_ns())
