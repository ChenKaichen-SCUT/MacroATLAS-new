"""Check actual wire writes, including interrupted ASK. Needs private extracted evidence."""
from pathlib import Path
import json,hashlib,csv,sys
dst=Path(sys.argv[1]);dst.mkdir(exist_ok=True)
def load(f):return json.loads(Path(f).read_bytes())
def journal(f):return list(map(json.loads,f.read_bytes().splitlines()))
def encode(o):return json.dumps(o,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def table(name,rows):
    with (dst/name).open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
repairs=[];atlas=[]
original=load("out/protocol/plan.json")
for s in csv.DictReader(open('out/protocol/schedule.csv')):
    uid=s['pack_id'];tag=Path('vm/official/runs')
    label=dict(pack=uid,component=s['component_id'],property_id=s['property_id'],seed=s['seed'])
    a=tag/(uid+'-A')
    r=load(a/'receipt.json')
    raw=(a/'stdout').read_text()+(a/'stderr').read_text()
    data=[v for v in csv.reader(raw.splitlines()) if v and v[0]=='/in/job.trace']
    observer=a/'out/queries.tsv'
    lines=observer.read_text().splitlines() if observer.exists() else []
    atlas.append(label|dict(task=s['task_kind'],task_csv=bool(data),parent_exit=r['exit_code'],stack_error='StackOverflowError' in raw,
                query_rows=len(lines),graph_export=(a/'out/graph.json').is_file(),actual_native_execution='UNOBSERVED',
                terminal=load('out/delivery/'+uid+'-A.json')['delivery']))
    if s['task_kind']!='repair':continue
    d=tag/(uid+'-M')
    rec=load(d/'receipt.json')
    n=d/'out/native'
    f=load(n/'target.json')
    ret=f['retention']
    events=journal(n/'events.jsonl')
    marks=journal(n/'intent.jsonl')
    rows=[v for v in marks if v['event']=='PLAN']
    starts=[(i,e) for i,e in enumerate(events) if e['event']=='START' and e['header'][0]=='ASK']
    asked=[]
    for i,e in starts:
        seq=e['header'][5]
        write,=[z for z in marks if z['event']=='FLUSH' and z['op']=='ASK' and z['seq']==seq]
        qid,*literals=e['payload'].split()
        plan,=[p for p in rows if p['hash']==qid and p['session']==write['session'] and p['seq']<=seq]
        assert sha(encode(plan['query']))==qid and sha(e['payload'].encode())==e['header'][12]
        assert plan['atNs']<=e['atNs']<=write['atNs']<=rec['elapsed_ns']
        answer=events[i+1] if i+1<len(events) else {}
        if answer:assert answer['event']=='RETURN' and write['atNs']<=answer['atNs']
        asked.append((plan,write,answer,len(literals),e))
    first,sent,answer,literals,begin=asked[0]
    b=first['query']['layer']
    st=load(n/'result.json') if (n/'result.json').exists() else None
    if st:assert st['actualCalls']==len(asked) and st['firstVerifiedNs']<=st['elapsedNs']<=rec['elapsed_ns']
    result=load('out/delivery/'+uid+'-M.json')
    close=(st or {}).get('steps',[])
    segments=[e['header'] for e in events if e['event']=='START' and e['header'][0] in ('BEGIN','APPEND')]
    transfers=sum(bool(k['transfer']) for k in close)
    repairs.append(label|dict(terminal=result['delivery'],P=ret['P'],upper=ret['upper'],minimum=ret['lower'],
           M0=f['M'],D0=f['D'],E0=f['E'],mu=b['mu'],t=b['t'],cap=b['cap'],lo=b['minimum'],m=first['query']['m'],k=first['k'],
           B07_eligible=ret['hereditary'],B07_applied=transfers,B08_flushed=sum(bool(q['query']['layer'] and
               (q['query']['layer']['full'] or q['query']['layer']['equal'])) for q,*_ in asked),
           pair_bits=b['membership'],assumptions=literals,first=first['query']['kind'],base=b['base'],first_hash=first['hash'],
           journal_ns=first['atNs'],flush_ns=sent['atNs'],remaining_ms=begin['budgetMs'],reply=answer.get('status','UNRETURNED'),
           first_worker_ns=answer.get('workNs','NA'),first_checked_ns=st['firstVerifiedNs'] if st else 'NA',
           ASK=len(asked),returned=sum(bool(x[2]) for x in asked),variables=segments[-1][10],
           clauses=sum(h[11] for h in segments),base_variables=segments[0][10],added_gates=first['gates'],
           total_ns=rec['elapsed_ns'],outcome=str(result.get('cost_vector','NA')),closed=bool(st and (n/'end.json').exists()),
           outside=close[-1]['outside']['reason'] if close else 'UNRESOLVED'))
table('wire.csv',repairs)
table('atlas_observations.csv',atlas)
summary=dict(repair_calls=len(repairs),ASK_flushed=sum(x['ASK'] for x in repairs),ASK_returned=sum(x['returned'] for x in repairs),
             B08_flushed=sum(x['B08_flushed'] for x in repairs),B07_exclusions=sum(x['B07_applied'] for x in repairs),
             A_stack=sum(x['stack_error'] for x in atlas),A_task_records=sum(x['task_csv'] for x in atlas),A_query_rows=sum(x['query_rows'] for x in atlas))
(dst/'wire.json').write_bytes(encode(summary)+b'\n')
print(summary)
