"""Independent invariants from the closed ledgers. Does not import study code."""
from pathlib import Path
import hashlib,json,collections,sys,csv,statistics,datetime,math
from collections import Counter,defaultdict
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def obj(p):return json.loads(p.read_bytes())
def records(p):return [json.loads(s) for s in p.read_bytes().splitlines()]
def readcsv(p):return list(csv.DictReader(p.open(encoding='utf8')))
def write(p,o):p.write_bytes((json.dumps(o,ensure_ascii=False,sort_keys=True,indent=1)+'\n').encode())
def require(b,msg):
    if not b:raise ValueError(msg)
def check(base,v,out):
    exp=base/'exp';l=base/'ledger';plan=exp/'plan'
    runs=records(v/'runs.jsonl');steps=records(v/'steps.jsonl');queries=records(v/'queries.jsonl')
    tasks=readcsv(plan/'tasks.csv');slots=readcsv(plan/'slots.csv')
    cross=obj(v/'cross.json')
    f=obj(exp/'freeze.json');g0=obj(plan/'g0.json');g2=obj(plan/'g2.json')
    end=obj(l/'LEARNING_CLOSED');b=obj(l/'BATCH')
    require(end['manifest']==b['manifest']==sha(exp/'frozen.sha256')==cross['frozen'],'manifest')
    require(sha(base/'stage/batch.tar')==(base/'stage/batch.sha256').read_text().split()[0],'batch tar')
    for p,h in g0['env'].items():require(sha(base/p)==h,p)
    require(sha(base/'env/guest.ext4')==g2['guest_ext4'],'guest')
    require(f['mode']=='frozen' and f['dispatches']==0 and g0['dispatches']==0 and g2['formal_dispatch']==0,'preflight')
    require(f['proof']['utc']<min(g2['variants_utc'].values()) and max(g2['variants_utc'].values())<f['time_utc'],'chronology')
    for k,h in f['proof']['sha256'].items():require(sha(exp/'proof'/k)==h,k)
    for t in tasks:
        raw=(exp/'inputs'/t['task_id']/'original.trace').read_bytes()
        require(hashlib.sha256(raw).hexdigest()==t['original_sha256'] and len(raw)==int(t['bytes']) and
                hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==t['git_blob'],'source')
    boot_ids={r['boot_id'] for r in runs}
    resources=[]
    for bid in sorted(boot_ids):
        sess=l/'session'/bid
        env=lambda k:(sess/k).read_text(encoding='utf8')
        require(sha(sess/'native.sha256')==sha(plan/'M.sha256') and 'rq3=batch' in env('cmdline'),'machine tree')
        resources.append(dict(vcpus=int(env('nproc')),no_swap=len(env('swaps').splitlines())==1,kernel='7.0.0-56-generic' in env('version'),
                      memory_kib=int(env('meminfo').split()[1]),ubuntu='24.04.5' in env('os'),python=env('python').strip(),
                      jvm='21.0.13.1' in env('jvm'),MHz=next(float(x.split(':')[1]) for x in env('cpuinfo').splitlines() if 'cpu MHz' in x),
                      cpu='i7-13700F' in env('cpuinfo'),mounted=obj(sess/'preflight.json')['mounted']))
    log=(base/'formal.log').read_text().splitlines()
    launches=[x.split() for x in log if x.startswith('BEGIN ')]
    finished=[x.split() for x in log if x.startswith('END ')]
    require(log[-3:-1]==['BATCH_OK','init return 0'] and int((base/'formal.exit').read_text())==0,'closed')
    require(len(runs)==len(slots)==len(launches)==len(finished)==end['rows']==1869,'total')
    intervals={};gap=0;leftovers=0;native=0
    for r,t,a,z in zip(runs,slots,launches,finished,strict=True):
        require(all(r[k]==v for k,v in t.items()),'slot fields')
        require(a[1:4]==[r['slot_id'],r['task_id'],r['arm']] and z[1:3]==[r['slot_id'],r['arm']] and int(z[3])==r['exit_code'],'log coverage')
        require(abs(float(z[4])-r['wall_ns']/1e9)<0.00000051,'exit time')
        require(r['build']==f['trees'][r['arm']]['build'] and r['deadline_ns']==r['start_ns']+180000000000,'build/time')
        gap+=r['start_ns']<intervals.get(r['boot_id'],0);intervals[r['boot_id']]=r['cleanup_ns']
        leftovers+=int('populated 0' not in r['group_events'])
        native+=int(r['terminal'])
        require(all(stamp<=r['cleanup_ns'] for _,_,stamp in r['orphans']),'orphan cleanup')
        require(r['success']==bool(r['protocol_ok'] and r['delivered'] and r['report_ok'] and r['source_valid']),'delivery')
        if r['success']:
            require(r['proof_audit']=='closed' and r['claim']=='OPTIMAL' and r['native_vector']==r['recomputed_vector'] and
                  r['stop'] in ('EMPTY','BOUND') and r['exit_code']==0 and r['wall_ns']<=180000000000,'optimal claim')
        else:require(r['claim']=='NONE' and not r['witness_sha256'] and r['termination'] in ('TIMEOUT','TRANSLATION_CAPACITY'),'unsuccessful claim')
    byslot=defaultdict(list);byquery=defaultdict(list);perslot=defaultdict(list)
    for s in steps:byslot[s['slot_id']].append(s)
    for q in queries:
        byquery[q['slot_id'],q['step']].append(q);perslot[q['slot_id']].append(q)
    for r in runs:
        arm=r['arm'];slist=byslot[r['slot_id']];qlist=perslot[r['slot_id']]
        require(len(slist)==r['prefixes'] and len(qlist)==r['logicalQueries'],'prefix/plan count')
        require([x['call'] for x in qlist if x['sent']]==list(range(1,r['actualCalls']+1)),'ASK call order')
        for field,k in [('returned','returnedCalls'),('completed','completedCalls'),('verified','verifiedCalls')]:
            require(sum(x[field] for x in qlist)==r[k],k)
        if arm=='BASE':
            require(len(slist)==1 and slist[0]['m']==r['C'] and slist[0]['kBefore']==-1 and
                   all(q['kind'] in ('FEASIBLE','LEVEL') for q in qlist),'BASE')
        if arm!='FULL':
            require(all(q['after'] is None and q['incumbent'] is None and q['k']==q['k0'] and
                      q['effective_base'] in ('FEASIBLE','LEVEL') for q in qlist),'independent prefix')
        if r['termination']=='TIMEOUT':
            require(len([x for x in qlist if x['sent'] and not x['returned']])==1 and r['last_event']=='FLUSH' and r['external_timeout'],'pending ASK')
        for s in slist:
            q=byquery[r['slot_id'],s['step']]
            if not s['closed']:continue
            require(s['loaded'] and s['ended'] and s['actualCalls']==sum(x['verified'] for x in q),'step complete')
            if arm!='FULL':
                require(s['kBefore']==s['kAfter']==r['k0'] and not s['inherited'] and s['inheritNs']==0 and
                    (s['fromCall'] is None or any(t['logical_status']=='SAT' and t['call']==s['fromCall'] for t in q)),'no inheritance')
            if s['inherited']:require(arm=='FULL' and q[-1]['kind']=='DELTA' and q[-1]['logical_status']=='UNSAT','DELTA')
    same=0
    for r in readcsv(v/'contrasts.csv'):
        a,b=r['X'],r['Y'];scope=r['track']
        ab=[[x,y] for x,y in [(g[a],g[b]) for g in ({z['arm']:z for z in runs[i:i+3]} for i in range(0,len(runs),3))]
                         if scope=='all' or x['track']==scope]
        ratios=[x['wall_ns']/y['wall_ns'] for x,y in ab if x['success'] and y['success']]
        delta=sum((x['wall_ns'] if x['success'] else 180000000000)-(y['wall_ns'] if y['success'] else 180000000000) for x,y in ab)/len(ab)/1e9
        require(math.isclose(float(r['median_time_ratio']),statistics.median(ratios),rel_tol=1e-10) and
                math.isclose(float(r['Avg180_drop_s']),delta,rel_tol=1e-10),'ratios/Avg180')
        require(sum(int(r[k]) for k in ('N00','N01','N10','N11'))==len(ab)==int(r['N']) and
                int(r['N11'])==len(ratios)==int(r['work_n']),'fixed pairs')
        same+=1
    actual={k:sum(x[k] for x in runs) for k in ('actualCalls','logicalQueries','returnedCalls','completedCalls','verifiedCalls')}
    public=dict(paths=len({t['relative_path'] for t in tasks}),blobs=len({t['git_blob'] for t in tasks}),
       objectives=Counter(t['objective'] for t in tasks),tracks=Counter(t['track'] for t in tasks),
       compatibility_changes=sum(bool(x['changes']) for x in obj(plan/'inventory.json').values()),
       trees={k:sorted([n for n,h in v['files'].items() if h!=g0['native'][n]]) for k,v in f['trees'].items()},
       functions=len((exp/'proof/locations.tsv').read_bytes().splitlines())-1,rule_rows=len((exp/'proof/map.tsv').read_bytes().splitlines())-1,
       resources=resources,boots=len(boot_ids),manifest=end['manifest'],chronology=[f['proof']['utc'],min(g2['variants_utc'].values()),f['time_utc']],
       start_utc=datetime.datetime.fromtimestamp(int(launches[0][4])/1e9,datetime.timezone.utc).isoformat(),
       end_utc=datetime.datetime.fromtimestamp(end['utc_ns']/1e9,datetime.timezone.utc).isoformat(),
       started=len(launches),ended=len(finished),receipts=sum(1 for _ in (l/'raw').glob('*/receipt.json')),
       indices=sum(1 for _ in (l/'raw').glob('*/index.json')),seals=sum(1 for _ in (l/'raw').glob('*/STARTED')),
       archive_bytes=sum(int(x['bytes']) for x in readcsv(v/'archives.csv')),
       archive_files=sum(int(x['files']) for x in readcsv(v/'archives.csv')),
       slots_by_track=Counter(x['track'] for x in slots),arms=Counter(x['arm'] for x in slots),
       unique_tokens=len({r['token'] for r in runs}),unique_pairs=len({(r['task_id'],r['arm']) for r in runs}),
       overlap=gap,unclean=leftovers,reaped_orphans=sum(len(x['orphans']) for x in runs),native_terminal=native,
       official_claims=Counter(r['claim'] for r in runs),terminations=Counter(r['termination'] for r in runs),
       proof=Counter(str(r['proofLevel']) for r in runs if r['success']),protocol=sum(x['protocol_ok'] for x in runs),
       graph_and_report=sum(bool(x['source_valid'] and x['report_ok']) for x in runs),distinct_graphs_within_slots=sum(r['unique_graphs_checked'] for r in runs),
       verified_claims=sum(x['proof_audit']=='closed' for x in runs),conflicts=len(obj(v/'conflicts.json')),issues=cross['issues'],
       comparisons=cross['counts'],counters=actual,steps=len(steps),closed_steps=sum(s['closed'] for s in steps),
       discharged=Counter(q['action'] for q in queries),sat=sum(q['logical_status']=='SAT' for q in queries),
       negative=sum(q['logical_status']=='UNSAT' for q in queries),open_sent=sum(q['sent'] and not q['returned'] for q in queries),
       exceptions=len(readcsv(v/'exceptions.csv')),pairs=len(readcsv(v/'pairs.csv')),contrasts=same,
       summary=len(readcsv(v/'summary.csv')),mechanisms=len(readcsv(v/'mechanisms.csv')))
    write(out,public)
    print('CHECKED',public['started'],public['closed_steps'],actual,flush=True)
if __name__=='__main__':check(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
