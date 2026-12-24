"""Guest file identity, host export and ordered terminal checks."""
from shared import *
DR=Path(__file__).resolve().parents[1]
def config():return load(DR/'protocol/protocol.json')
def manifest(folder):
    base=Path(folder)
    files={}
    for pattern in ('M/method/**/*','M/target/classes/**/*','M/scripts/solve_extensions.py','M/lib/AlloyMax-1.0.3.jar',
                 'AO/bin/Atlas.jar','AO/lib/open-wbo','SO/*.py','A/bin/Atlas.jar','A/lib/open-wbo','S/*.py'):
        for f in sorted(base.glob(pattern)):
            if f.is_file():files[str(f.relative_to(base))]=fhash(f)
    return files

def export(repos):
    cfg=config()
    for a in ['M','A','S']:
        rev=cfg['pinned'][a]['rev']
        data=sp.check_output(['git','-C',repos[['M','A','S'].index(a)],'ls-tree','-r','-z',rev])
        for line in data.split(b'\0')[:-1]:
            info,name=line.split(b'\t',1)
            p=Path(a)/name.decode()
            b=os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
            assert info.split()[-1].decode()==hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),name
    files=manifest('.')
    assert files['M/target/classes/ReleaseSolver.class']==(DR/'validation/algorithm/class.sha256').read_text().split()[0]
    for pattern in ['M/scripts/audit5/*.py','M/scripts/verify_source_certificate.py','observer-*.diff','M/scripts/ReleaseSolver.java']:
        for p in sorted(Path().glob(pattern)):files[str(p)]=fhash(p)
    save('out/protocol/export.json',dict(commits={a:b['rev'] for a,b in cfg['pinned'].items() if b['run']},installed=files))

def stage(batch,d):
    base=Path(d);assert batch in ('batch','probes')
    files=manifest(base)
    locked=load('out/protocol/export.json')
    expected={k:h for k,h in locked['installed'].items() if k.startswith(('M/method/','M/target/','M/lib/','AO/','SO/'))
              or k=='M/scripts/solve_extensions.py' or batch=='probes' and k.startswith(('A/','S/'))}
    assert files==expected,(set(files)^set(expected),[k for k in files if files[k]!=expected.get(k)])
    assert not set(p.name for p in base.iterdir())&{'r','diagnosis','private','raw','audit','out','kits','artifacts','datasets'}
    assert {p.name for p in (base/'root').iterdir()}=={'dispatch.py'}
    calls=load(Path(batch)/'calls.json')
    assert {p.name for p in (base/'batch').iterdir()}=={'calls.json'}|{t['file'] for t in calls['calls']}
    assert len(calls['calls'])==len({(t['id'],t['tool']) for t in calls['calls']})
    for f in [*(base/'batch').iterdir(),base/'root/dispatch.py',base/'env/bin/python3',base/'java/bin/java',base/'java/lib/server/libjvm.so',base/'init']:
        files[str(f.relative_to(base))]=fhash(f)
    assert files['root/dispatch.py']==fhash(DR/'reproduce/dispatch.py')
    assert files['batch/calls.json']==fhash(Path(batch)/'calls.json')
    for t in calls['calls']:assert files['batch/'+t['file']]==t['sha256']
    plan=fhash('out/protocol/plan.json') if batch=='batch' else None
    p=dict(plan=plan,candidate=locked['commits']['M'],files=files)
    save(base/'root/identity.json',p)
    save('out/protocol/'+batch+'-guest.json',p)

def receipts(tag):
    lines=Path('vm/'+tag+'.serial').read_text(errors='replace').splitlines()
    folder=Path('vm')/tag/'runs'
    if tag=='evaluation':
        assert lines.count('BLIND_DONE')==1
        keys={p.stem for p in Path('blind').glob('*.case')}
        assert {p.stem for p in folder.glob('*.json')}==keys
        return
    batch='batch' if tag=='official' else 'probes'
    jobs=load(batch+'/calls.json')['calls']
    identity=load('out/protocol/'+batch+'-guest.json')
    assert load(folder/'identity.json')==identity and identity['candidate']==config()['pinned']['M']['rev']
    lines=[l for l in lines if l.startswith(('START ','DONE ','ALL_DONE'))]
    assert lines[-1]=='ALL_DONE '+str(len(jobs)) and len(lines)==2*len(jobs)+1
    actual=[]
    for i,t in enumerate(jobs):
        uid=t['id']+'-'+t['tool']
        assert lines[2*i]=='START '+str(i)+' '+t['id']+' '+t['tool']
        assert lines[2*i+1].split()[:3]==['DONE',t['id'],t['tool']]
        d=folder/uid
        rec=rawcheck(d)
        assert rec['uid']==i+3000 and rec['denied_paths']==4+4*i
        assert all(rec[k]==v for k,v in t.items())
        assert rec['candidate']==identity['candidate'] and rec['plan']==identity['plan']
        assert rec['env']==dict(PATH='/env/bin:/java/bin:/bin',LANG='C.UTF-8',HOME='/runs/'+uid+'/out',RQ_OUT='/runs/'+uid+'/out',PYTHONHASHSEED='0')
        assert rec['elapsed_ns']>0 and (rec['deadline'] or rec['elapsed_ns']<180000000000)
        assert rec['start_ns']>= (actual[-1]['end_ns'] if i else 0)
        assert rec['end_ns']-rec['start_ns']==rec['elapsed_ns']
        if batch=='batch':assert 'strace' not in str(rec['argv'])
        actual.append(dict(ordinal=i+1,id=t['id'],tool=t['tool'],uid=rec['uid'],sha256=fhash(d/'receipt.json'),
                           elapsed_ns=rec['elapsed_ns'],exit=rec['exit_code'],deadline=rec['deadline'],start_ns=rec['start_ns'],end_ns=rec['end_ns']))
    assert {f.name for f in folder.iterdir() if f.is_dir()}=={t['id']+'-'+t['tool'] for t in jobs}
    f=Path('out/protocol')/(tag+'-terminal.json')
    if f.exists():assert load(f)==actual
    else:save(f,actual)
    print('Terminal receipts',tag,len(actual))

def claim():
    from delivery import validate_frozen
    validate_frozen()
    cfg=load('out/protocol/freeze.json')
    assert cfg['image']==fhash('vm/official.img') and cfg['plan']==fhash('out/protocol/plan.json')
    assert cfg['inputs']==fhash('out/protocol/batch-guest.json')
    assert cfg['candidate']==config()['pinned']['M']['rev']
    with Path('vm/claimed.json').open('x') as f:
        f.write(compact(cfg)+'\n')
        f.flush();os.fsync(f.fileno())

if __name__=='__main__':
    op,*args=sys.argv[1:]
    if op=='export':export(args)
    elif op=='stage':stage(*args)
    elif op=='verify':receipts(*args)
    elif op=='claim':claim()
    elif op=='freeze':
        save('out/protocol/freeze.json',dict(image=fhash('vm/official.img'),plan=fhash('out/protocol/plan.json'),
             inputs=fhash('out/protocol/batch-guest.json'),candidate=config()['pinned']['M']['rev']))
    else:raise ValueError(op)
