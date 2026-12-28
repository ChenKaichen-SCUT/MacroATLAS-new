"""Post-run evidence checks for the closed batch, read-only. No learner or solver calls."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json, csv, sys, tarfile, io, gzip, subprocess
base=Path(sys.argv[1]).resolve()
root=base/'exp'
src=base/'ledger'
def read(p): return json.loads(p.read_bytes())
def verify(ok, message):
    if not ok: raise ValueError(message)
def lines(p): return [json.loads(x) for x in p.read_bytes().splitlines()]
def entries(p):
    with p.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def unpack(d):
    blob=subprocess.check_output(['zstd','-dc',str(d/'data.tar.zst')])
    with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
        return {p.name.removeprefix('./'):tar.extractfile(p).read() for p in tar if p.isfile()}
runs=lines(src/'review/runs.jsonl')
results=lines(src/'review/rq1.jsonl')
commands=read(root/'protocol/commands.json')
meta={t['task_id']:t for t in entries(root/'plan/tasks.csv')}
chains=[]
summary=Counter()
def dispatch(d,k,t):
    header=read(d/'STARTED')
    receipt=read(d/'receipt.json')
    want=[meta[t['task_id']]['sketch'] if x=='<plan.sketch>' else x for x in commands[k]]
    verify(want==header['argv']==receipt['argv'] and receipt['slot']==header['slot']==t,d)
    verify(receipt['deadline_ns']-receipt['start_ns']==180_000_000_000,d)
    verify(receipt['token']==header['token'] and receipt['boot_id']==header['boot_id'],d)
    verify(not receipt['observer_error'],d)
    if chains: verify(chains[-1]['cleanup_ns']<=receipt['start_ns'],d)
    chains.append(receipt)
    return receipt
for r,t in zip(runs,entries(root/'plan/slots.csv'),strict=True):
    k=t['tool']; d=src/'raw'/t['slot_id']
    p=dispatch(d,k,t)
    verify(p['wall_ns']==r['wall_ns'] and r['protocol_ok'] and r['started'] and r['capture_ok'],d)
    verify(r['original_sha256']==t['original_sha256']==meta[t['task_id']]['original_sha256'],d)
    summary['learning']+=1
    if r['delivered']:
        verify(r['wall_ns']<=180_000_000_000 and r['report_ok'],d)
        summary['delivered']+=1
        summary['source_valid']+=int(r['source_valid'])
    if k=='A':
        verify(r['weighted_selected'],d)
        summary['weighted_selected']+=1
        if not r['native_launches']:
            verify(r['termination'] in ('TRANSLATION_CAPACITY','OOM'),d)
            summary['failed_before_native']+=1
        if r['delivered']:
            verify(r['child_wait']==['0'] and r['native_launches']>0,d)
            summary['A_delivery_with_native']+=1
    if k=='F' and r['termination']=='EXPECTED_STOP':
        verify(p['match_persisted_ns']==p['end_ns'] and r['expected_hit'],d)
        summary['first_match_stops']+=1
closure=read(src/'LEARNING_CLOSED')
verify(closure['rows']==len(runs) and chains[-1]['cleanup_ns']<=closure['monotonic_ns'],'learning boundary')
m={r['slot_id']:r for r in runs if r['tool']=='M'}
for r,t in zip(results,entries(root/'plan/rq1.csv'),strict=True):
    d=src/'checks'/t['check_id']
    a=m[t['m_slot']]; b=meta[t['task_id']]
    verify(b['task_id']==a['task_id']==r['task_id'] and r['original_sha256']==b['original_sha256']==a['original_sha256'],d)
    if r['answer']=='NOT_RUN':
        verify(a['claim']=='NONE' and a['termination']=='TIMEOUT' and not (d/'STARTED').exists() and r['check_count']==0,d)
        summary['no_claim']+=1
        continue
    p=dispatch(d,'Z',t)
    verify(p['start_ns']>=closure['monotonic_ns'],d)
    files=unpack(d)
    state=json.loads(files['out/progress.json'])
    claim=json.loads(files['claim.json'])
    verify(set(claim)=={'task_id','original_sha256','m_slot','kind','threshold','witness_sha256'},d)
    verify(claim['threshold']==state['threshold']==a['recomputed_vector']==a['native_vector'],d)
    verify(state['inventory']==read(root/'inputs'/t['task_id']/'meta.json')['inventory'],d)
    verify(state['check_count']==r['check_count']==1 and state['z3_version']=='4.14.1',d)
    verify(state['m']==min(state['C'],state['threshold'][-1]-1) if state['p'] is None or state['threshold'][0]==state['p'] else state['m']==state['C'],d)
    query=gzip.decompress(files['out/query.smt2.gz'])
    verify(sha256(query).hexdigest()==state['query_sha256']==r['query_sha256'],d)
    verify(query.count(b'(check-sat)')==1 and query.rstrip().endswith(b'(check-sat)'),d)
    verify('out/legend.json' in files and 'out/spans.json' in files and 'out/access.jsonl' in files,d)
    accesses=[json.loads(x)[1] for x in files['out/access.jsonl'].splitlines()]
    verify('/input/original.trace' in accesses and '/input/claim.json' in accesses,d)
    verify(not any(str(f).startswith(('/study/', '/rq/', '/concrete/', '/ledger/')) for f in accesses),d)
    summary['query_files_verified']+=1
    if r['answer']=='TIMEOUT':
        verify(state['stage']=='check' and r['rq1_status']=='UNRESOLVED' and p['wall_ns']>=180_000_000_000,d)
        summary['check_timeout']+=1
    else:
        verify(r['answer']==state['status']=='UNSAT' and r['rq1_status']=='OPT_CONFIRMED' and state['stage']=='done' and p['wall_ns']<=180_000_000_000,d)
        summary['strict_improvement_excluded']+=1
verify(len({x['boot_id'] for x in chains})==1,'unexpected boot change')
verify(len(chains)==len({x['token'] for x in chains}),'token reuse')
verify(chains[-1]['cleanup_ns']<=read(src/'CHECKS_CLOSED')['monotonic_ns'],'oracle phase boundary')
print(json.dumps(dict(sorted(summary.items())),indent=2))
