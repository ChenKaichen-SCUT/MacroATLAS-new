"""Stage exactly the files checked in G2. Refuse to restage a started batch."""
from pathlib import Path
import hashlib,json,sys,datetime,os,tarfile
from static import csvs,sha,read,H,root
os.chdir(root)
mode=sys.argv[1];assert mode in ('draft','frozen') and sys.flags.dont_write_bytecode
stage=root.parent/'stage'
assert not (root.parent/'ledger/raw').exists() and not (root.parent/'ledger/BATCH').exists()
if mode=='frozen':assert all(Path(p).exists() for p in ('audit/replay.py','audit/decisions.py','audit/wire.py','proof/flow.md','plan/scoring.json'))
def files():
    for p in sorted(Path('.').rglob('*')):
        if p.is_file() and str(p) not in ('freeze.json','frozen.sha256') and p.parts[0] not in ('review','archive'):
            assert '__pycache__' not in p.parts
            yield p.as_posix()
known={p:sha(p) for p in files()}
meta=dict(schema=1,mode=mode,time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
          proof_commit='327423aa5552e78e9afc0f01e2d8b5cb7a5b203c',proof=read('proof/G1.json'),g0=read('plan/g0.json'),
          versions=read('plan/pins.json'),rq2=read('plan/rq2-machine.json'),trees=read('variants/whitelist.json'),
          software={p:h for p,h in known.items() if not p.startswith(('inputs/','trees/'))},
          limits=dict(timeout_ms=180000,physical_ports=1000000,matrix_bytes=33554432,gates=2000000),
          slots=csvs('slots.csv'),scoring=read('plan/scoring.json') if mode=='frozen' else 'draft',
          dispatches=0)
Path('freeze.json').write_bytes((json.dumps(meta,sort_keys=True,indent=1,ensure_ascii=False)+'\n').encode())
known['freeze.json']=sha('freeze.json')
Path('frozen.sha256').write_bytes(''.join(h+'  '+n+'\n' for n,h in sorted(known.items())).encode())
with tarfile.open(stage/'batch.tar','w') as out:
    for name in [*known,'frozen.sha256']:
        info=out.gettarinfo(name,arcname=name);info.mtime=0;info.uid=info.gid=0;info.uname=info.gname=''
        info.mode=0o444
        with open(name,'rb') as f:out.addfile(info,f)
(stage/'batch.sha256').write_bytes((sha(stage/'batch.tar')+'  batch.tar\n').encode())
print(mode,len(known),sha('freeze.json'),sha('frozen.sha256'),sha(stage/'batch.tar'))
