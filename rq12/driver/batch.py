"""Durable serial queue. Learning and symbolic checks have a hard phase boundary."""
from machine import *
import csv,traceback,platform
sys.path.insert(0,str(root/'review'))
from derive import minimal,digest,need

def decide(mode,t,base,prior=None):
    spec=json.dumps(dict(mode=mode,t=t,base=str(base) if base else None,prior=prior)).encode()
    p=sp.run(['python3','-B',str(root/'review/observe.py')],input=spec,stdout=sp.PIPE,stderr=sp.PIPE)
    if p.returncode: raise RuntimeError(p.stderr.decode(errors='replace')[-2000:])
    return json.loads(p.stdout)
def keep(d,j,rec,verdict):
    durable(d/'assessment.json',verdict)
    index=dict(assessment_sha256=sha(d/'assessment.json'),row_sha256=digest(verdict['row']),
               original_sha256=verdict['row']['original_sha256'],task_id=verdict['row']['task_id'],
               input='inputs/'+verdict['row']['task_id']+'/original.trace',recorded_utc_ns=time.time_ns())
    if rec is not None:
        if (j/'data/manifest.json').exists():
            (j/'data/manifest.json').unlink()
        if (d/'data.tar.zst.part').exists():
            (d/'data.tar.zst.part').rename(d/('partial-'+uuid.uuid4().hex))
        if (d/'data.tar.zst').exists(): (d/'data.tar.zst').rename(d/('previous-'+uuid.uuid4().hex+'.tar.zst'))
        packed=archive(j,d)
        durable(d/'receipt.json',rec)
        index.update(archive=packed,receipt_sha256=sha(d/'receipt.json'),token=rec['token'],started_sha256=sha(d/'STARTED'))
    durable(d/'index.json',index,True)
    if j.exists(): shutil.rmtree(j)

def dispatch(t,meta,prior=None):
    learning=prior is None; mode='learning' if learning else 'judgment'
    key=t['slot_id' if learning else 'check_id']
    d=evidence/('raw' if learning else 'checks')/key
    j=scratch/key; d.mkdir(exist_ok=True)
    if (d/'index.json').exists():
        idx=read(d/'index.json')
        need(sha(d/'assessment.json')==idx['assessment_sha256'],'assessment changed '+key)
        return read(d/'assessment.json')['row']
    a=t['tool'] if learning else 'Z'
    claim=None if learning else minimal(prior)
    if not learning and claim is None:
        assessment=decide(mode,t,None,prior); keep(d,j,None,assessment); return assessment['row']
    view=root/'inputs'/t['task_id']/{'S':'sketch.trace','F':'flie.trace'}.get(a,'original.trace')
    need(sha(view)==meta[{'F':'F_sha','S':'S_sha'}.get(a,'original_sha256')],'changed input')
    if (d/'STARTED').exists():
        if not (j/'data/receipt.json').exists():
            raise RuntimeError('INTERRUPTED. Never restart '+key+'. Preserve all evidence before resuming.')
        rec=read(j/'data/receipt.json')
        need(rec['token']==read(d/'STARTED')['token'],'resume token')
    else:
        if j.exists(): raise RuntimeError('unsealed work directory before dispatch '+key)
        need(shutil.disk_usage(evidence).free>8*1024**3 and shutil.disk_usage(scratch).free>10*1024**3,'free space pause')
        j.mkdir(); cp=None
        if claim is not None:
            cp=j/'claim.json'; durable(cp,claim,True)
        print('BEGIN',key,t['task_id'],a,time.time_ns(),flush=True)
        rec=measure(j,d,t,a,view,meta,cp)
    if claim is not None and not (j/'data/claim.json').exists(): durable(j/'data/claim.json',claim,True)
    assessment=decide(mode,t,j/'data',prior)
    row=assessment['row']
    keep(d,j,rec,assessment)
    if learning:
        print('END',key,a,row['termination'],row['source_valid'],round(row['wall_ns']/1e9,6),str(row.get('validation_reason'))[:160],flush=True)
        if not row['protocol_ok']: raise RuntimeError('pause for protocol issue '+key)
    else:
        print('END',key,row['rq1_status'],row['answer'],row.get('reason'),flush=True)
        if row['answer']=='ERROR' and row.get('reason')!='OOM': raise RuntimeError('pause for oracle error '+key)
    return row

def queue():
    start()
    for name in ('raw','checks','review','session'): (evidence/name).mkdir(exist_ok=True)
    manifest=sha(root/'protocol/frozen.sha256')
    if (evidence/'BATCH').exists(): need(read(evidence/'BATCH')['manifest']==manifest,'frozen identity')
    else: durable(evidence/'BATCH',dict(manifest=manifest,utc_ns=time.time_ns()),True)
    boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    details={k:Path('/proc/'+k).read_text() for k in ['cpuinfo','meminfo','swaps','cmdline','version']}
    durable(evidence/'session'/(boot+'.json'),dict(**details,utc_ns=time.time_ns(),monotonic_ns=now(),os=platform.platform()),True)
    for fn in ('native.sha256','dependencies.sha256'):
        sp.run(['sha256sum','--quiet','-c',str(root/'protocol'/fn)],cwd='/',check=True)
    tasks={r['task_id']:r for r in csv.DictReader((root/'plan/tasks.csv').open())}
    slots=list(csv.DictReader((root/'plan/slots.csv').open()))
    checks=list(csv.DictReader((root/'plan/rq1.csv').open()))
    need((len(tasks),len(slots),len(checks))==(623,2007,623),'schedule')
    inputs={k:read(root/'inputs'/k/'meta.json') for k in tasks}
    for k,m in inputs.items():
        need(m['original_sha256']==tasks[k]['original_sha256']==sha(root/'inputs'/k/'original.trace'),'input')
    main={}
    for slot in slots:
        row=dispatch(slot,inputs[slot['task_id']])
        if slot['tool']=='M': main[slot['slot_id']]=row
    need(len(main)==623,'M rows')
    if not (evidence/'LEARNING_CLOSED').exists(): durable(evidence/'LEARNING_CLOSED',dict(utc_ns=time.time_ns(),rows=2007,monotonic_ns=now()),True)
    for item in checks:
        r=main[item['m_slot']]
        need(r['task_id']==item['task_id'] and r['original_sha256']==item['original_sha256'],'link')
        dispatch(item,inputs[item['task_id']],r)
    durable(evidence/'CHECKS_CLOSED',dict(utc_ns=time.time_ns(),rows=623,monotonic_ns=now()))
    sp.run(['python3','-B',str(root/'review/recompute.py'),str(evidence),str(evidence/'review'),'--from-indices'],check=True)
    print('LEDGERS_WRITTEN',flush=True)
if __name__=='__main__':
    try: queue()
    except BaseException:
        traceback.print_exc()
        failure=traceback.format_exc()
        durable(evidence/('pause-'+str(time.time_ns())+'.json'),dict(reason=failure))
        raise
