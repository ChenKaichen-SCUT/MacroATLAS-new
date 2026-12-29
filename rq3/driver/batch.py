"""One ordered M-only queue. Never launch a sealed slot. Review is a separate, offline process."""
from machine import *
import csv,traceback
def need(x,why):
    if not x:raise RuntimeError(why)
def dispatch(t,f,manifest):
    key=t['slot_id']; arm=t['arm']
    d=evidence/'raw'/key; j=scratch/key; d.mkdir(exist_ok=True)
    tree=f['trees'][arm]['digest']
    view=root/'inputs'/t['task_id']/'original.trace'
    need(sha(view)==t['original_sha256'],'input')
    if (d/'index.json').exists():
        i=read(d/'index.json')
        need(i['manifest']==manifest and i['slot']==t and i['tree']==tree,'record identity')
        need(sha(d/'receipt.json')==i['receipt_sha256'] and sha(d/'STARTED')==i['started_sha256']
            and sha(d/'data.tar.zst')==i['archive']['sha256'],'changed record')
        return read(d/'receipt.json')
    if (d/'STARTED').exists():
        need((j/'data/receipt.json').is_file(),'INTERRUPTED. Do not relaunch '+key)
        rec=read(j/'data/receipt.json')
        need(not (j/'jail').exists() or not any(x.split()[4].startswith(str(j/'jail')+'/') for x in Path('/proc/self/mountinfo').read_text().splitlines()),'attached jail')
        if (j/'data/manifest.json').is_file():
            names=read(j/'data/manifest.json')
            need(all(sha(j/'data'/n)==h for n,h in names.items()),'recovery manifest')
            (j/'data/manifest.json').rename(d/('manifest-recovered-'+uuid.uuid4().hex))
        for name in ['data.tar.zst.part','data.tar.zst']:
            if (d/name).exists():(d/name).rename(d/('preserved-'+uuid.uuid4().hex))
    else:
        need(not j.exists() and not list(d.iterdir()),'unsealed residue')
        need(shutil.disk_usage(evidence).free>8*1024**3 and shutil.disk_usage(scratch).free>10*1024**3,'free space pause')
        j.mkdir()
        print('BEGIN',key,t['task_id'],arm,time.time_ns(),flush=True)
        rec=measure(j,d,t,view,tree,manifest)
    a=read(d/'STARTED')
    need(rec['slot']==a['slot']==t and rec['token']==a['token'] and a['manifest']==manifest and a['tree']==tree,'binding')
    need('populated 0' in rec['group_events'] and rec['end_ns']==rec['exit_ns'],'cleanup')
    packed=archive(j,d)
    durable(d/'receipt.json',rec)
    index=dict(slot=t,tree=tree,manifest=manifest,archive=packed,receipt_sha256=sha(d/'receipt.json'),
               token=rec['token'],started_sha256=sha(d/'STARTED'),recorded_utc_ns=time.time_ns())
    durable(d/'index.json',index,True)
    err=(j/'data/stderr').read_text(errors='replace')
    shutil.rmtree(j)
    print('END',key,arm,rec['exit_code'],round(rec['wall_ns']/1e9,6),packed['bytes'],flush=True)
    need(not rec['observer_error'] and not any(x in err for x in ('ModuleNotFoundError','NoClassDefFoundError',
         'No module named','Could not find or load main class','UnsatisfiedLinkError')),'observer/dependency')
    return rec

def queue():
    start()
    f=read(root/'freeze.json'); manifest=sha(root/'frozen.sha256')
    slots=list(csv.DictReader((root/'plan/slots.csv').open()))
    need(slots==f['slots'] and len(slots)==1869,'schedule')
    raw=evidence/'raw';raw.mkdir(exist_ok=True)
    if (evidence/'BATCH').exists():need(read(evidence/'BATCH')['manifest']==manifest,'frozen identity')
    else:
        need(not list(raw.iterdir()),'foreign slots')
        durable(evidence/'BATCH',dict(manifest=manifest,utc_ns=time.time_ns()),True)
    known={x.name for x in raw.iterdir()}
    need(known=={t['slot_id'] for t in slots[:len(known)]},'non-prefix evidence')
    need(all((raw/t['slot_id']/'index.json').is_file() for t in slots[:max(0,len(known)-1)]),'gap')
    ends={}; tokens=set()
    for t in slots:
        rec=dispatch(t,f,manifest); b=rec['boot_id']
        need(rec['start_ns']>=ends.get(b,0) and rec['token'] not in tokens and not rec['observer_error'],'overlap/token')
        ends[b]=rec['cleanup_ns']; tokens.add(rec['token'])
    need(len(tokens)==1869,'total')
    if not (evidence/'LEARNING_CLOSED').exists():
        durable(evidence/'LEARNING_CLOSED',dict(rows=len(slots),manifest=manifest,utc_ns=time.time_ns(),monotonic_ns=now()),True)
if __name__=='__main__':
    try: queue()
    except BaseException:
        traceback.print_exc()
        durable(evidence/('STOP-'+uuid.uuid4().hex),dict(error=traceback.format_exc(),utc_ns=time.time_ns()),True)
        raise
