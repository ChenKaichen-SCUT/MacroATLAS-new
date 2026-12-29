"""G4 queue and pair integrity, without consulting prior results."""
from replay import *
from itertools import combinations
def compare(by):
    tally=Counter()
    for t,arms in by.items():
        need(len(arms)==3,'incomplete block')
        for arm in arms:
            a=arms[arm];last=None
            for m,g in sorted(a['closed'].items()):
                need(last is None or g is not None and g>=last,f'{t} {arm} monotonicity {m}')
                last=g
            for other,b in arms.items():
                if b.get('graph'):
                    M,v=b['graph']
                    need(not a.get('unsat'),f'{t} {arm} UNSAT contradicted by {other}')
                    for m,g in a['closed'].items():
                        if M<=m:
                            need(g is not None and g>=v,f'{t} {arm} {m} contradicted by {other}')
                            tally['projected_comparisons']+=1
        for x,y in combinations(arms,2):
            a,b=arms[x],arms[y]
            if a.get('graph') and b.get('graph'):
                need(a['graph'][1]==b['graph'][1],f'{t} {x} {y} vector')
                tally['equal_objectives']+=1
            for k in ('models','closed'):
                for m in a[k].keys()&b[k].keys():
                    need(a[k][m]==b[k][m],f'{t} {x} {y} {k} width {m}')
                    tally['common_'+k]+=1
        for k in ('first','static'):
            a,b=arms['A_ONLY'],arms['FULL']
            if k in a and k in b:
                need(a[k]==b[k],f'{t} {k} mismatch')
                tally['same_'+k]+=1
    return dict(tally)
def review(ledger,dest):
    need(sys.flags.optimize==0 and dest.resolve()!=ledger.resolve() and not dest.resolve().is_relative_to(ledger.resolve()),'separate review directory required')
    dest.mkdir(exist_ok=False,parents=True)
    f=read(root/'freeze.json');manifest=sha(root/'frozen.sha256')
    for ln in (root/'frozen.sha256').read_text(encoding='utf8').splitlines():
        h,k=ln.split('  ',1);need(sha(root/k)==h,'freeze '+k)
    need(f['mode']=='frozen' and read(ledger/'BATCH')['manifest']==manifest==read(ledger/'LEARNING_CLOSED')['manifest'],'manifest identity')
    allslots=list(csv.DictReader((root/'plan/slots.csv').open(encoding='utf8')))
    need(allslots==f['slots'] and len(allslots)==len({(s['task_id'],s['arm']) for s in allslots})==1869,'schedule')
    need(set(x.name for x in (ledger/'raw').iterdir())=={s['slot_id'] for s in allslots},'slot coverage')
    inventories=read(root/'plan/inventory.json')
    tokens=set();ends={};links=defaultdict(dict);trouble=[];runs=[];steps=[];indices=[]
    with (dest/'queries.jsonl').open('w',encoding='utf8',newline='\n') as qs:
        for i,t in enumerate(allslots,1):
            sid=t['slot_id'];arm=t['arm'];task=t['task_id'];d=ledger/'raw'/sid
            link=links[task][arm]=dict(closed={},models={},source={})
            row=dict(t,protocol_ok=False,success=False,termination='PROTOCOL_ERROR',evidence='raw/'+sid+'/data.tar.zst')
            ss=[];qr=[]
            try:
                r,pack=check_dispatch(t,d,f,manifest,tokens,ends)
                row.update({k:r[k] for k in ('token','pid','boot_id','start_ns','end_ns','deadline_ns','cleanup_ns','wall_ns',
                        'exit_ns','watchdog_ns','memory_events','peak_bytes','exit_code','orphans','group_events','utc_ns','view_sha256')})
                row.update(archive_sha256=pack['sha256'],tree=f['trees'][arm]['digest'])
                indices.append(dict(slot_id=sid,index=sha(d/'index.json'),**pack))
                files=unpack(d,pack)
                original=(root/'inputs'/task/'original.trace').read_bytes()
                audit(t,files,r,f['trees'][arm],inventories[task],parse(original),original,ss,qr,link,row)
                del files
            except Exception as exc:
                trouble.append(dict(slot_id=sid,evidence=row['evidence'],why=str(exc),trace=traceback.format_exc()))
                row.update(protocol_ok=False,success=False,proof_audit='requires investigation',termination='PROTOCOL_ERROR')
                print('REVIEW',sid,str(exc),flush=True)
            row['penalty_ns']=(row['wall_ns'] if row['success'] else B) if row['protocol_ok'] else None
            for q in qr:qs.write(enc(q)+'\n')
            runs.append(row);steps.extend(ss)
            if i%50==0 or i==len(allslots):print('READ',i,'issues',len(trouble),flush=True)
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
if __name__=='__main__':sys.exit(review(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()))
