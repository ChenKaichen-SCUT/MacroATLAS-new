"""Offline G4. Accepts a frozen run and an empty destination. No learner dependency."""
from pathlib import Path
import sys,csv,json,traceback,tarfile,re,os
try:import zstandard as zstd
except ImportError:from compression import zstd
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'audit/concrete'))
from source import parse,identity,ARITY
from check import assess
from wire import *
from decisions import Proof,validate_static
from sessions import prefix,COUNTS,KINDS
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def value(x):return 'NA' if x is None else enc(x) if type(x) in (list,dict,bool) else x
def table(p,rows):
    with p.open('w',encoding='utf8',newline='') as f:
        keys=list(dict.fromkeys(k for row in rows for k in row))
        w=csv.DictWriter(f,fieldnames=keys,lineterminator='\n')
        w.writeheader()
        for row in rows:w.writerow({k:value(row.get(k)) for k in keys})
def write(p,x):p.write_bytes((enc(x)+'\n').encode())
B=180000000000
ARGV=['python3','-B','scripts/solve_extensions.py','--request','/input/original.trace','--timeout-ms','180000','--output','/out/native']
ENV=dict(PATH='/usr/bin:/bin',HOME='/tmp',LC_ALL='C.UTF-8',TZ='UTC',PYTHONDONTWRITEBYTECODE='1',CAPTURE='/out')
def check_dispatch(slot,d,f,manifest,tokens,ends):
    idx=read(d/'index.json');a=read(d/'STARTED');r=read(d/'receipt.json');pid=read(d/'pid.json')
    need(idx['slot']==a['slot']==slot==r['slot'] and a['tool']==r['tool']==slot['tool']=='M' and slot['timeout_ms']=='180000','slot')
    need(idx['manifest']==manifest==a['manifest'] and idx['tree']==a['tree']==f['trees'][slot['arm']]['digest'],'tree')
    need(a['argv']==r['argv']==ARGV and a['environment']==ENV and a['cwd']=='/study/M' and a['internal_seconds']==180,'command')
    need(a['token']==idx['token']==r['token']==pid['token'] and a['token'] not in tokens and
         all(pid[k]==r[k] for k in pid) and r['pid']>0,'unique PID/token')
    tokens.add(a['token'])
    need(idx['started_sha256']==sha(d/'STARTED') and idx['receipt_sha256']==sha(d/'receipt.json') and
         slot['original_sha256']==a['view_sha256']==r['view_sha256'],'input receipt')
    boot=r['boot_id'];p=read(d.parents[1]/'session'/boot/'preflight.json')
    need(a['boot_id']==boot==p['boot'] and p['manifest']==manifest and p['mode']=='frozen' and p['mounted']
         and p['trees'][slot['arm']]==a['tree'],'environment')
    need(r['deadline_ns']==r['start_ns']+B and r['wall_ns']==r['exit_ns']-r['start_ns']>0 and
         ends.get(boot,0)<=r['start_ns']<=r['spawned_ns']<=r['exit_ns']==r['end_ns']<=r['cleanup_ns'],'wall clock or overlap')
    need(r['observer_error'] is None and r['match_persisted_ns'] is None and not r['stream_count']
         and 'populated 0' in r['group_events'] and all(x>=r['deadline_ns'] for x in r['watchdog_ns']),'cleanup or observer')
    ends[boot]=r['cleanup_ns']
    return r,idx['archive']
def unpack(d,a):
    path=d/'data.tar.zst'
    need(path.stat().st_size==a['bytes'] and sha(path)==a['sha256'],'archive hash')
    files={}
    with path.open('rb') as fl:
        stream=zstd.ZstdDecompressor().stream_reader(fl) if hasattr(zstd.ZstdDecompressor,'stream_reader') else zstd.open(fl,'rb')
        with stream,tarfile.open(fileobj=stream,mode='r|') as tar:
            for item in tar:
                if item.isdir():continue
                k=item.name.removeprefix('./')
                need(item.isfile() and k not in files and not k.startswith('/') and '..' not in k.split('/'),'tar member')
                files[k]=tar.extractfile(item).read()
    m=files.pop('manifest.json')
    need(len(files)==a['files'] and H(m)==a['manifest'] and {k:H(x) for k,x in files.items()}==json.loads(m),'archive member hashes')
    need(all(files[k]==(d/k).read_bytes() for k in ('pid.json','receipt.json')) and files['stream']==b'','receipt mirror')
    return files

def audit(t,files,r,tree,meta,parsed,original,steps,queries,link,out):
    raw={k[11:]:b for k,b in files.items() if k.startswith('out/native/')}
    inv=parsed['inv'];n=inv['n'];C=inv['C'];arm=t['arm']
    def load(k):
        data=raw.get(k+'.json',b'')
        if data.endswith(b'\n'):return json.loads(data)
    cmd=load('command');obj=load('result');end=load('end');bd=load('bounds');target=load('target')
    closed=end is not None and obj is not None
    stdout=files['stdout'];stderr=files['stderr']
    logs=stdout+stderr+raw.get('worker.log',b'')
    need(not any(x in logs for x in (b'ModuleNotFoundError',b'NoClassDefFoundError',b'UnsatisfiedLinkError',b'No module named',
           b'Could not find or load main class',b'Error opening zip file')),'dependency')
    status=obj['status'] if obj else None; diag=obj.get('diagnostic') if obj else None
    stage=obj.get('failedStage') if obj else None
    oom=bool(r['memory_events'].get('oom_kill') or b'OutOfMemoryError' in logs or b'MemoryError' in stderr)
    late=r['wall_ns']>B or bool(r['watchdog_ns'])
    capacity=('layout' if 'physical capacity exceeded' in (diag or '') else 'gate' if 'configured circuit limit' in (diag or '') else 'other') if status=='CAPACITY' else None
    if oom:term='OOM'
    elif late:term='TIMEOUT'
    elif not closed:term='CRASH' if r['exit_code'] else 'INVALID_OUTPUT'
    else:term={'OPTIMAL':'OK','UNSAT':'UNSAT','TIMEOUT':'TIMEOUT','CAPACITY':'TRANSLATION_CAPACITY','UNKNOWN':'UNKNOWN'}.get(status,'CRASH')
    out.update(termination=term,capacity=capacity,failedStage=stage,diagnostic=diag,native_status=status,terminal=closed,
         external_timeout=late,internal_timeout=status=='TIMEOUT',oom=oom,protocol=tree['protocol'],build=tree['build'],n=n,C=C,
         final_scope=n+C,inventory=identity(inv),mixed_lengths=meta['mixed_lengths'],objective_kind=inv['objective'],
         proofLevel=obj.get('proofLevel') if obj else None,returned_scope=obj.get('effectiveScope') if obj else None,
         raw_hashes=[H(stdout),H(stderr)],claim='NONE',delivered=False,source_valid=None,report_ok=None,
         native_vector=obj.get('objective') if obj else None,recomputed_vector=None,directions=obj.get('directions') if obj else None,
         witness_sha256=None,proof_audit='unresolved',partial=term not in ('OK','UNSAT'),source_audit='source-audited')
    need(out['inventory']==meta['inventory'] and inv['sha']==t['original_sha256']==meta['original_sha256'],'original identity')
    if not cmd:
        need(not closed,'terminal without command');out.update(last_event='PID',proof_audit='no command');return
    need(cmd==dict(build=tree['build'],protocol=tree['protocol'],semantics='atlas-release',scopePolicy='final-scope',engine='macro',
             fallback=False,timeoutMs=180000,limits=dict(PORT_BITS=1000000,MATRIX_BYTES=33554432,GATE_LIMIT=2000000)),'native identity')
    if 'input.trace' in raw or closed:
        need(raw['input.trace']==original and H(raw['request.json'])==meta['request_hash'] and
             json.loads(raw['request.json'])==dict(schema=1,trace='original.trace',B=inv['s']),'envelope')
    rid=digest([inv['sha'],meta['request_hash'],cmd]);out['requestId']=rid
    if closed:
        need(end['closed'] and end['elapsedNs']==obj['elapsedNs'] and
             all(end[k]==H(raw[v]) for k,v in [('resultHash','result.json'),('eventsHash','events.jsonl'),('intentHash','intent.jsonl')]),'end hashes')
        need(all(obj[k]==v for k,v in cmd.items()) and obj['sourceHash']==inv['sha'] and obj['requestHash']==meta['request_hash']
             and obj['B']==inv['s'] and obj['effectiveScope']==n+C,'native request')
        if not late and not oom:
            line=json.loads(stdout.strip().splitlines()[-1])
            need(all(line[k]==obj[k] for k in ('status','objective','diagnostic','elapsedNs')) and
                 r['exit_code']==int(status not in ('OPTIMAL','UNSAT')),'stdout or exit')
        if status not in ('OPTIMAL','UNSAT'):
            need(not any(obj.get(k) is not None for k in ('witness','objective','gains','proofNs','certificate','domain')),'failure claim')
        need(obj['elapsedNs']<B or status=='TIMEOUT','native deadline')
    events=jsonl(raw.get('events.jsonl',b''),closed);intent=jsonl(raw.get('intent.jsonl',b''),closed)
    msgs,plans=frames(events,intent,rid,raw)
    out['last_event']=max(events+intent,key=lambda x:x['atNs'])['event'] if events or intent else stage or 'read'
    out['last_seq']=len(msgs);out['last_status']=msgs[len(msgs)]['status'] if msgs else None
    out['last_complete_seq']=max((x['seq'] for x in msgs.values() if x['status']),default=None)
    out['last_complete_event']='end.json' if closed else out['last_event']
    if obj:
        clock_check(obj,msgs)
        for k in 'readNs inferenceNs buildNs cnfNs loadNs appendNs solveNs transportNs verifyNs cleanupNs firstVerifiedNs elapsedNs'.split():
            out[k]=obj.get(k)
    f=validate_static(arm,rid,bd,target,inv,meta['allocation']) if bd else None
    if f and arm!='BASE':
        link['static']=digest({k:v for k,v in f.items() if k!='proofIds'})
    proof=Proof(arm,rid,f,inv)
    out.update(static_conflict=f['impossible'] if f else None,k0=proof.k0 if f else None,
          M0=f.get('M') if f else None,D0=f.get('D') if f else None,E0=f.get('E') if f else None,
          m0=(C if arm=='BASE' else f.get('M') if f else None))
    cache={}
    def graph_check(g):
        gh=digest(g)
        if gh not in cache:
            a=assess(parsed,g)
            need(a['source_valid'],'invalid recorded graph '+str(a.get('violation')))
            v=a['vector'];E=len(a['edges']);M=len(g['nodes'])-n
            need(v[-1]==E==M+sum(len(set(ch))==2 for _,ch in g['nodes']),'edge identity')
            if len(v)>1:need(len(a['retained'])==v[0],'retention count')
            cache[gh]=dict(objective=v,directions=['MAX','MIN'] if len(v)==2 else ['MIN'],
                            gains=v[:-1]+[-v[-1]],Eall=E,operatorAll=M,Vall=n+M)
        return cache[gh]
    directories={}
    for path in raw:
        hit=re.match(r'step-(\d+)-(\d+)/',path)
        if hit:
            num,m=map(int,hit.groups());need(directories.setdefault(num,m)==m,'duplicate width')
    if f and not f['impossible'] and stage in ('layout','construct','base CNF','BEGIN') and obj:
        ix=len(obj['steps'])+1;directories.setdefault(ix,C if arm=='BASE' else proof.k0+ix)
    need(not directories or f and not f['impossible'] and sorted(directories)==list(range(1,len(directories)+1)),'prefix inventory')
    need({x['step'] for x in msgs.values()}|{x['query']['step'] for x in plans}<=directories.keys(),'message outside session')
    prev=0
    for j,m in sorted(directories.items()):
        need(m==(C if arm=='BASE' else proof.k0+j) and 1<=m<=C and (arm!='BASE' or j==1),'physical allocation')
        if j>1:need(steps[-1].get('reason')=='OPEN','post-stop restart')
        w=n+m;roles=int(bool(inv['caps']))+int(any(ARITY[k]==2 for k in inv['caps']))
        row=dict(slot_id=t['slot_id'],task_id=t['task_id'],arm=arm,track=t['track'],step=j,n=n,C=C,m=m,w=w,attempted=True,
                 actual_w=None,ports=roles*m*(n+w-1)//2,matrixBytes=8*w*w,M0=f['M'],D0=f['D'],E0=f['E'],k0=proof.k0,
                 allocation_hash=meta['allocation'],evidence=out['evidence']+f'!out/native/step-{j}-{m}')
        rec=obj['steps'][j-1] if obj and j<=len(obj['steps']) else None
        if row['ports']>1000000 or row['matrixBytes']>33554432:
            need(capacity=='layout' and not rec,'layout guard')
        elif capacity=='layout' and not rec:raise ValueError('unexplained layout guard')
        messages=[x for x in msgs.values() if x['step']==j]
        need(not messages or messages[0]['seq']==prev+1,'step message order')
        if messages:prev=messages[-1]['seq']
        prefix(proof,row,raw,messages,[p for p in plans if p['query']['step']==j],graph_check,parsed,queries,rec,link)
        steps.append(row)
    out.update(unique_graphs_checked=len(cache),prefixes=len(steps),closed_prefixes=sum(x['closed'] for x in steps),
       m_attempted_max=max(directories.values(),default=None),m_loaded_max=max((x['m'] for x in steps if x['loaded']),default=None),
       m_closed_max=max((x['m'] for x in steps if x['closed']),default=None),entered_second=len(steps)>1,
       completed_first=bool(steps and steps[0]['closed']),local_transfer=len(proof.transfers),transfer_read=proof.b07_read,
       transfer_tight=proof.b07_tight,inheritances=sum(bool(x.get('inherited')) for x in steps),
       inheritNs=sum(x.get('inheritNs',0) for x in steps),delta_seeds=sum(x.get('base')=='DELTA' and bool(x.get('seed')) for x in steps),
       stop=obj['certificate']['reason'] if closed and obj.get('certificate') else None)
    for key in ('Vars','Clauses'):
        sizes=[x[key] for x in steps if x['closed']]
        out['peak'+key]=max(sizes,default=None)
        out['cumulative'+key]=sum(sizes) if sizes else None
    for k in KINDS:out['ask_'+k]=sum(q['sent'] and q['kind']==k for q in queries)
    for k in ('EXTEND','DELTA'):
        out[k+'_asks']=sum(q['sent'] and q['effective_base']==k for q in queries)
        out[k+'_uses']=sum(q['logical_status'] is not None and q['effective_base']==k for q in queries)
        out[k+'_steps']=len({q['step'] for q in queries if q['logical_status'] is not None and q['effective_base']==k})
    out['tight_asks']=sum(q['sent'] and q['tighter'] for q in queries)
    out['tight_logical']=sum(q['logical_status'] is not None and q['tighter'] for q in queries)
    out['k_increases']=sum(x['closed'] and x['kAfter']>x['kBefore'] for x in steps)
    for k,field in zip(COUNTS,[None,'sent','returned','completed','verified']):
        out[k]=sum(q[field] for q in queries) if field else len(queries)
        if obj:out['native_'+k]=obj[k]
    out['counter_evidence']='complete' if closed and all(out[k]==obj[k] for k in COUNTS) else 'observed lower bound'
    if obj and status in ('OPTIMAL','UNSAT'):
        need(len(steps)==len(obj['steps'])==out['closed_prefixes'] and (not steps or all(row['closed'] for row in steps)),'closure')
        need(all(out[k]==obj[k] for k in COUNTS) and len({obj[k] for k in COUNTS[1:]})==1,'total decisions')
        for k in ('logicalQueries','actualCalls','returnedCalls','completedCalls','verifiedCalls','baseBuilds','baseLoads',
                  'solverInstances','baseVars','baseClauses','appendBatches','addedVars','addedClauses','assumptions',
                  'loadConflicts','staticDischarges','reusedProofs'):
            need(sum(x['stats'][k] for x in obj['steps'])==obj[k],'aggregate '+k)
        need(obj['firstVerifiedNs']==next((q['checkedNs'] for q in queries if q['logical_status']=='SAT'),None),'first graph')
        need(not any(obj[k] for k in ('alloyRenderCalls','alloyParseCalls','kodkodTranslateCalls')),'legacy backend')
        negative=any(x['status'] in ('UNSAT','LOAD_CONFLICT') for x in msgs.values())
        need(obj['proofLevel']==('conditional-on-decisions' if negative else 'no-negative-decision'),'proof level')
        proof.root(obj,bd['allocation'],steps[-1]['session'] if steps else None)
        if status=='OPTIMAL':
            v=graph_check(obj['witness'])
            out.update(source_valid=True,report_ok=all(obj[k]==v[k] for k in ('objective','directions','gains')),
                       recomputed_vector=v['objective'],witness_sha256=digest(obj['witness']),M=v['operatorAll'],E=v['Eall'])
            need(out['report_ok'],'final vector')
            link['graph']=(v['operatorAll'],v['gains'])
        if term in ('OK','UNSAT'):
            need(not r['still_live_at_parent_exit'] and not r['orphans'],'lingering children')
            out.update(delivered=term=='OK',claim=status)
        out['proof_audit']='closed' if closed else 'partial'
    else:out['proof_audit']='no final claim'
    link['unsat']=out['claim']=='UNSAT'
    if not closed:
        out['evidence_limit']='incomplete terminal, only observed events and complete rows'
    elif out['counter_evidence']!='complete':
        out['evidence_limit']='failure interrupted logical query or verification; retain native totals separately'
    else:out['evidence_limit']=None
    out['protocol_ok']=True
    out['success']=bool(out['protocol_ok'] and out['delivered'] and out['source_valid'] and out['report_ok'])
