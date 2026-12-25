"""Cross-check the host's serial evidence with every guest receipt."""
from plan import *
def rawdir():
    dirs=sorted(Path('raw').glob('batch-*/runs'))
    assert len(dirs)==1
    return dirs[0]
def collect():
    c=load('prereg/committed.json');manifest=load('batch/calls.json')
    started=[];end={};sessions={};s=0
    for p in sorted(Path('vm').glob('batch.*.serial'),key=lambda p:int(p.name.split('.')[1])):
        lines0=p.read_text(errors='replace').splitlines()
        cfg=json.loads(lines0[0]);assert cfg['image']==c['image']
        argv=cfg['command']
        assert argv[2]=='0,2,4,6' and argv[argv.index('-smp')+1]=='4' and argv[argv.index('-m')+1]=='8192M'
        assert argv[argv.index('-nic')+1]=='none'
        assert any(x.split()==['BOOT',c['bundle'],c['plan'],str(c['total'])] for x in lines0)
        for line in lines0:
            if line.startswith('START '):
                _,slot=line.split()
                assert slot not in started
                started.append(slot);sessions[slot]=s
            if line.startswith('DONE '):
                _,k,h=line.split();assert k not in end and k==started[-1]
                end[k]=h
        s+=1
    assert started==[k['slot'] for k in manifest['calls']] and len(end)==len(started)==1126
    root=rawdir()
    assert set(end)=={p.name for p in root.iterdir()}
    assert len(set(end.values()))==len(end)
    prev={}
    for i,(r,ref,t) in enumerate(zip(table('kit/anchors/slots.csv'),lines(fp),manifest['calls'],strict=True)):
        k=r['slot'];d=root/k;tool=r['tool'];sess=sessions[k]
        assert sha(d/'receipt.json')==end[k] and k==ref['slot']==t['slot']
        rec=load(d/'receipt.json');st=load(d/'started.json')
        assert rec['input_sha']==ref['input_sha'] and all(rec[p]==v for p,v in t.items())
        assert rec['uid']==3000+i and rec['plan']==c['plan'] and rec['bundle']==c['bundle']
        assert all(st[p]==rec[p] for p in ('slot','plan','bundle','uid'))
        assert prev.get(sess,0)<=st['arrival_ns']<=rec['start_ns']<rec['end_ns']
        prev[sess]=rec['end_ns']
        assert rec['end_ns']-rec['start_ns']==rec['elapsed_ns'] and rec['deadline']==(rec['elapsed_ns']>=180000000000)
        if rec['kill_at']:assert rec['kill_at']>=rec['start_ns']+180000000000 and rec['cleanup_ns']==rec['end_ns']-rec['kill_at']
        assert rec['denied']>=9+4*i
        assert rec['files']=={str(p.relative_to(d)):sha(p) for p in d.rglob('*') if p.is_file() and p!=d/'receipt.json'}
        assert rec['files']['input.trace']==t['trace']
        assert rec['cwd']=={'M':'/M','A':'/AO','S':'/SO'}[tool]
        assert rec['env']==dict(PATH='/env/bin:/java/bin:/bin',LANG='C.UTF-8',HOME='/out',RQ_OUT='/out',PYTHONHASHSEED='0')
        assert rec['argv']=={'M':'python3 -B scripts/solve_extensions.py --request /in/job.trace --timeout-ms 180000 --output /out/native'.split(),
          'A':'java -Djava.library.path=./lib -cp bin/Atlas.jar cmu.s3d.ltl.app.CLIKt -f /in/job.trace -s OpenWBOWeighted -T 180'.split(),
          'S':'python3 -B main.py -i /in/job.trace -s'.split()+[t['sketch'],'-m','tree']}[tool]
        yield r,ref,d,rec
def context(r,z):
    return load('tasks/'+r['task']+'.json'),load(Path('public_inputs')/z['pack_sha'][:24]/'common.json')
def hide(t,b,z,meta):
    from oracle import replace,frozen
    assert len(b['aps'])==len(set(t['aps']))==len(t['aps'])
    return dict(domain=t['track'],unit=t['unit'],property=t['property'],aps=t['aps'],
       formula=replace(frozen(meta['formula']),dict(zip(b['aps'],t['aps']))),reverse=bool(int(z['pack_sha'][-1],16)&1))
