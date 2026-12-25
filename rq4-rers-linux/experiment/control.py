"""Orchestration. Only dispatch may start a batch."""
from plan import *
import os,sys,time,subprocess as sp,platform
def call(*argv):
    return sp.run(list(argv),check=True)
def external(expected=None,results=False):
    args=['python3','-B','kit/check_ledger.py','--plan',fp]
    if expected:args+=['--expected-sha',expected]
    if results:args+=['--results','review/results.jsonl']
    call(*args)
def native(script,*args):call('env/bin/python','-B','experiment/'+script,*args)
def preflight(isolate):
    assert not Path('batch').exists()
    isolate('adapt.sh')
    isolate('parse.sh',dirs=('inventory',),extras=('public_inputs','M/method','A/bin','AO/bin','S','upstream/rq4-diagnosis/reproduce/ReadTask.java'))
    tag='trial1'
    if not Path('evidence/trial1-0').exists():
        call('python3','-B','experiment/trials.py',tag)
        call('bash','experiment/image.sh',tag)
        native('host.py',tag)
    assert sha('experiment/guest.py')==sha('vm/stage-trial1/root/guest.py')
    if not Path('protocol/observation-probes.json').exists():native('probes.py',tag)
    else:
        checks=load('protocol/observation-probes.json')
        assert checks['calls']==load(tag+'/calls.json')['calls']
        for s,r in checks['guests'].items():
            assert sha(Path('evidence/trial1-0/runs')/s/'receipt.json')==r['receipt']
    native('faults.py',tag)
    if not Path('private/calibration/cross.json').exists():isolate('calibrate.py')
    tests=load('private/calibration/faults.json');second=load('private/calibration/cross.json')
    assert len(tests)==50 and len(second)==52
    summary=dict(faults=[dict(test=row['test'],input=digest(row['source']),actual=row['actual'],expected=row['expected']) for row in tests],
                 cross={k:digest(v) for k,v in second.items()},calibration={p.name:sha(p) for p in Path('private/calibration').glob('*.json')},
                 probes=sha('protocol/observation-probes.json'),pack_audit=sha('inventory/readback.json'),parsers=sha('inventory/native-parse.json'))
    Path('protocol/preflight.json').write_bytes(enc(summary)+b'\n')
    print('preflight OK',len(second),'source checks,',len(tests),'fault groups')
def reread(isolate):
    files=['inventory/'+k+'.json' for k in ['sample-audit','readback','rers-embedding','linux-embedding']]
    original=list(map(sha,files))
    for script in ['rers_check.py','linux_review.py','sample_audit.py','input_review.py']:
        isolate(script,dirs=('inventory',),extras=('source','private','tasks','sampling','public_inputs'))
    assert list(map(sha,files))==original
    for f in ['protocol/binaries.sha256','prereg/arms.sha256','prereg/probes.sha256']:
        call('sha256sum','--quiet','-c',f)
    assert load('protocol/preflight.json')['pack_audit']==sha('inventory/readback.json')
def seal():
    roots=['experiment','kit','protocol','public_inputs','prereg/arms.sha256','prereg/probes.sha256',fp,'source','private','tasks','sampling','inventory',
        'upstream','batch','vm/batch.img','vm/deps','vm/stage-batch/root/build.json','env','M','A','S','AO','SO','reproduce']
    data={}
    for name in roots:
        root=Path(name);assert root.exists(),name
        for f in sorted(root.rglob('*')) if root.is_dir() else [root]:
            if f.is_symlink():data[str(f)]='link '+os.readlink(f)
            elif f.is_file():data[str(f)]=sha(f)
    return data
def environment():
    cpu=next(s for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name'))
    return dict(kernel=platform.release(),arch=platform.machine(),cpu=cpu,affinity=[0,2,4,6],
        helpers={x:sha('/usr/bin/'+x) for x in ['bwrap','taskset','python3']})
def freeze(isolate):
    assert Path('protocol/preflight.json').exists()
    reread(isolate)
    create();external()
    call('bash','experiment/image.sh','batch')
    write('prereg/tree.json',seal())
    commit=dict(plan=sha(fp),total=len(lines(fp)),tree=sha('prereg/tree.json'),time_ns=time.time_ns(),environment=environment(),
             image=sha('vm/batch.img'),bundle=sha('vm/stage-batch/root/build.json'),seal='sha256')
    write('prereg/committed.json',commit)
    for root in ['prereg','batch','public_inputs','tasks','sampling','experiment','protocol','inventory','source','private','reproduce']:
        call('chmod','-R','a-w',root)
    print('PRE-DISPATCH',commit)
def pinned(expected=None,live=False):
    c=load('prereg/committed.json')
    assert sha(fp)==c['plan'] and sha('prereg/tree.json')==c['tree']
    if expected is not None:assert expected==c['plan']
    if live:
        assert c['environment']==environment()
        assert load('prereg/tree.json')==seal()
        assert c['image']==sha('vm/batch.img') and c['bundle']==sha('vm/stage-batch/root/build.json')
    else:
        for f,h in load('prereg/tree.json').items():
            if f.startswith(('vm/','A/','AO/','S/','SO/','env/')):continue
            p=Path(f)
            assert ('link '+os.readlink(p) if p.is_symlink() else sha(p))==h,f
    independent()
    return c['plan']
def run(a,isolate):
    if a.stage=='preflight':preflight(isolate)
    elif a.stage=='freeze':freeze(isolate)
    elif a.stage=='dispatch':
        assert a.frozen
        pinned(a.frozen,True);external(a.frozen)
        if a.dry_run:
            assert not a.resume_pending and not list(Path('vm').glob('batch.*.serial')) and not Path('vm/batch.data').exists()
            assert not Path('raw').exists()
            assert os.access('/dev/kvm',os.R_OK|os.W_OK)
            print('DRY RUN. Zero formal starts.');return
        from host import launch
        launch('batch',a.resume_pending)
    elif a.stage=='blind':
        h=pinned();native('blind.py');external(h,True)
    elif a.stage=='summarize':
        h=pinned();external(h,True);native('report.py')
    elif a.stage=='replay':
        assert a.offline
        h=pinned();external(h,True);native('recheck.py')
