"""Concurrent *offline* reading of independent slots. Dispatch and cross-checks stay in plan order."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'exp/audit'))
from ledger import *
from concurrent.futures import ProcessPoolExecutor
def prepare():
    global f, inventories
    f=read(root/'freeze.json')
    inventories=read(root/'plan/inventory.json')
def one(args):
    t,d,r,pack=args
    sid=t['slot_id'];arm=t['arm'];task=t['task_id']
    link=dict(closed={},models={},source={})
    row=dict(t,protocol_ok=False,success=False,termination='PROTOCOL_ERROR',evidence='raw/'+sid+'/data.tar.zst')
    ss=[];qr=[];problem=None
    try:
        row.update({k:r[k] for k in ('token','pid','boot_id','start_ns','end_ns','deadline_ns','cleanup_ns','wall_ns',
                     'exit_ns','watchdog_ns','memory_events','peak_bytes','exit_code','orphans','group_events','utc_ns','view_sha256')})
        row.update(archive_sha256=pack['sha256'],tree=f['trees'][arm]['digest'])
        files=unpack(d,pack)
        original=(root/'inputs'/task/'original.trace').read_bytes()
        audit(t,files,r,f['trees'][arm],inventories[task],parse(original),original,ss,qr,link,row)
    except Exception as exc:
        problem=dict(slot_id=sid,evidence=row['evidence'],why=str(exc),trace=traceback.format_exc())
        row.update(protocol_ok=False,success=False,proof_audit='requires investigation',termination='PROTOCOL_ERROR')
    row['penalty_ns']=(row['wall_ns'] if row['success'] else B) if row['protocol_ok'] else None
    return row,ss,qr,link,problem

def run(ledger,dest,n):
    need(sys.flags.optimize==0 and dest.resolve()!=ledger.resolve() and not dest.resolve().is_relative_to(ledger.resolve()),'separate review directory required')
    dest.mkdir(exist_ok=False,parents=True)
    prepare()
    manifest=sha(root/'frozen.sha256')
    for ln in (root/'frozen.sha256').read_text(encoding='utf8').splitlines():
        h,k=ln.split('  ',1);need(sha(root/k)==h,'freeze '+k)
    need(f['mode']=='frozen' and read(ledger/'BATCH')['manifest']==manifest==read(ledger/'LEARNING_CLOSED')['manifest'],'manifest identity')
    allslots=list(csv.DictReader((root/'plan/slots.csv').open(encoding='utf8')))
    need(allslots==f['slots'] and len(allslots)==len({(s['task_id'],s['arm']) for s in allslots})==1869,'schedule')
    need(set(x.name for x in (ledger/'raw').iterdir())=={s['slot_id'] for s in allslots},'slot coverage')
    tokens=set();ends={};links=defaultdict(dict);trouble=[];runs=[];steps=[];indices=[]
    def jobs():
        for t in allslots:
            d=ledger/'raw'/t['slot_id']
            r,pack=check_dispatch(t,d,f,manifest,tokens,ends)
            indices.append(dict(slot_id=t['slot_id'],index=sha(d/'index.json'),**pack))
            yield t,d,r,pack
    with (dest/'queries.jsonl').open('w',encoding='utf8',newline='\n') as qs,ProcessPoolExecutor(n,initializer=prepare) as pool:
        for i,(row,ss,qr,link,problem) in enumerate(pool.map(one,jobs()),1):
            if problem:
                trouble.append(problem)
                print('REVIEW',problem['slot_id'],problem['why'],flush=True)
                if len(trouble)<=4:print(problem['trace'],flush=True)
            links[row['task_id']][row['arm']]=link
            for q in qr:qs.write(enc(q)+'\n')
            runs.append(row);steps.extend(ss)
            if i%25==0 or i==len(allslots):print('READ',i,'issues',len(trouble),flush=True)
    comparison={}
    for t,group in links.items():
        try:
            counts=compare({t:group})
            for key,n in counts.items():comparison[key]=comparison.get(key,0)+n
        except Exception as exc:trouble.append(dict(task_id=t,why=str(exc),evidence=group))
    (dest/'runs.jsonl').write_bytes(''.join(enc(x)+'\n' for x in runs).encode())
    (dest/'steps.jsonl').write_bytes(''.join(enc(x)+'\n' for x in steps).encode())
    table(dest/'steps.csv',steps);table(dest/'archives.csv',indices)
    write(dest/'issues.json',trouble)
    write(dest/'cross.json',dict(counts=comparison,slots=len(runs),steps=len(steps),issues=len(trouble),tokens=len(tokens),
            sessions=len(ends),frozen=manifest,limitations=['SAT4J negatives conditional-on-decisions',
            'source-audited inference rules, gate provenance of predicates, static isolation and generation of suppressed fields']))
    return int(bool(trouble))
if __name__=='__main__':sys.exit(run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),int(sys.argv[3])))
