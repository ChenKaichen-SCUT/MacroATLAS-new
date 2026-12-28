"""Offline extraction and evidence checks. Imports no Z3, learner, or learned bound."""
import sys,hashlib,json,os,csv,traceback,re,gzip
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'concrete'))
from source import formula,parse,identity,LABEL,ARITY
from check import assess,interpret,expansion
BUDGET=180000000000
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def digest(v): return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def load(p): return json.loads(p.read_bytes())
def need(test,s):
    if not test: raise ValueError(s)
def origin(task):
    d=ROOT/'inputs'/task['task_id']; meta=load(d/'meta.json')
    src=parse((d/'original.trace').read_bytes()); inv=src['inv']
    need(inv['sha']==meta['original_sha256']==task['original_sha256'] and identity(inv)==meta['inventory'],'source binding')
    return src,meta

def graph_a(p,v):
    rows=defaultdict(list); members=defaultdict(set)
    for r in csv.reader(p.read_text().splitlines(),delimiter='\t'):
        if r[0]=='member': members[r[1].split('/')[-1]].add(r[2])
        else: rows[r[0]].append(r[1:])
    universe={r[0] for r in rows['DAGNode']}
    need(universe==members['DAGNode'] and len(universe)==len(rows['node']),'partial node list')
    def single(key):
        need(len(members[key])==1,'missing or ambiguous '+key)
        return next(iter(members[key]))
    literals=[single('x%d'%i) for i in range(v['n'])]
    need(members['Literal']==set(literals) and len(set(literals))==len(literals),'AP identities')
    ids=literals+[u for u,_,_,_ in rows['node'] if u not in members['Literal']]
    index={u:i for i,u in enumerate(ids)}; need(set(ids)==universe,'incomplete IDs')
    ports={u:(label,l,r) for u,label,l,r in rows['node']}
    need(set(ports)==universe,'duplicate node')
    nodes=[]
    for j,u in enumerate(ids):
        label,l,r=ports[u]
        if j<len(literals): tag='x'+str(j)
        else:
            tags=[k for k in ARITY if u in members[k]]
            need(len(tags)==1,'parent signature '+u); tag=tags[0]
        need(r=='null' or l!='null','right without left')
        nodes.append([tag,[index[a] for a in [l,r] if a!='null']])
    for key,i in [('l',1),('r',2)]:
        need({(u,t[i]) for u,t in ports.items() if t[i]!='null'}==set(map(tuple,rows[key])),'port capture '+key)
    need(rows['root']==rows['rootID'] and len(rows['root'])==1,'root mismatch')
    g=dict(root=index[rows['root'][0][0]],nodes=nodes,names={k:index[single(k)] for k in v['decl']})
    return g,ids,int(rows['scope'][0][0]),int(rows['pid'][0][0])

def tree_s(data,rev):
    refs={}; stream=[]; active=set()
    def term(i):
        need(i not in active and 0<=i<len(data['shared']),'bad shared formula')
        active.add(i); name,args=data['shared'][i]; name=rev.get(name,name)
        if args: stream.append(refs.setdefault(i,len(refs)))
        y=(LABEL.get(name,name),*(term(j) for j in args))
        active.remove(i); return y
    ast=term(data['root'])
    need(ast==formula(data['prefix'],rev),'prefix disagrees with cLTL')
    return ast,stream

def stream_check(path,src,p,match):
    expected={formula(f) for f in src['expected']}; first=None; count=0
    with path.open() as f:
        for line in f:
            stamp,term=line.rstrip('\n').split('\t',1); count+=1
            need(p['start_ns']<=int(stamp)<=p['cleanup_ns'],'invalid stream timestamp')
            if first is None and formula(term) in expected: first=(count,int(stamp),term)
    need(count==p['stream_count'],'enumeration count')
    if match is not None:
        need(first==(match['index'],match['received_ns'],match['prefix']) and first[0]==count and match['token']==p['token'],'first match provenance')
        need(first[1]<=p['match_persisted_ns']==p['end_ns']<=p['deadline_ns'],'match timing')
    else:
        need(first is None or first[1]>=p['deadline_ns'] or (p['match_persisted_ns'] or 0)>p['deadline_ns'],'lost expected event')

def receipt(p,t,meta):
    need(p['slot']==t and p['deadline_ns']==p['start_ns']+BUDGET,'slot/limit')
    need(p['wall_ns']==p['end_ns']-p['start_ns']>0 and p['end_ns']<=p['exit_ns']<=p['cleanup_ns'],'timing')
    key={'F':'F_sha','S':'S_sha'}.get(p['tool'],'original_sha256')
    need(p['view_sha256']==meta[key],'input view')
    need(p['observer_error'] is None,'observer '+str(p['observer_error']))

def learning(t,base):
    src,m=origin(t); v=src['inv']; a=t['tool']; path=base/'out'
    p=load(base/'receipt.json')
    r=dict(**t,started=True,protocol_ok=True,delivered=False,termination='UNKNOWN',wall_ns=p['wall_ns'],
           source_valid=None,report_ok=None,expected_hit=None,claim='NONE',capture_ok=True,
           evidence='raw/'+t['slot_id']+'/index.json',scope_source='source text',
           returned_scope=None,final_scope=m['final_scope'],mixed_lengths=m['mixed_lengths'],objective_kind=v['objective'],
           native_goal={'A':'first satisfiable scope, native objectives','M':'final domain optimal','F':'native normalized SAT enumeration' if t['track']=='constrained' else 'native normalized SAT first','S':'native tree completion'}[a],
           binding_provenance={'M':'witness.names','A':'Alloy sig extension','F':'existence on delivered AST','S':'cLTL sharing and identity existence'}[a],
           reported_value_matches=None,native_vector=None,recomputed_vector=None,validation_reason=None,
           pid=p['pid'],start_ns=p['start_ns'],end_ns=p['end_ns'],cleanup_ns=p['cleanup_ns'],boot_id=p['boot_id'],
           view_sha256=p['view_sha256'],exit_code=p['exit_code'],log_sha256=[sha(base/x) for x in ('stdout','stderr')])
    details={}; rc=p['exit_code']; output=(base/'stdout').read_text(errors='replace')
    errors=(base/'stderr').read_text(errors='replace'); logs=output+'\n'+errors
    def finish(stop,why=None):
        r.update(termination=stop,validation_reason=why)
        return r,details
    try:
        receipt(p,t,m)
        matched=p['match_persisted_ns'] and p['match_persisted_ns']<=p['deadline_ns']
        if a=='F' and t['track']=='constrained':
            need('handler installed /study/F/formulaBuilder/satQuerying.py' in output or rc!=0,'enumeration handler')
            stream_check(base/'stream',src,p,load(base/'match.json') if matched else None)
            details['enumerated']=p['stream_count']
        if a=='A':
            events=defaultdict(list); jvms={}
            for log in sorted(path.glob('jvm-*.tsv')):
                pid=int(log.stem[4:]); jvms[pid]=[]
                for ln in log.read_text(errors='replace').splitlines():
                    parts=ln.split('\t')
                    if len(parts)>=3:
                        stamp,key,*rest=parts; events[key].append([pid,*rest]); jvms[pid].append(parts)
            details['jvms']=jvms
            need(not events['OBSERVER_ERROR'],'Java capture')
            children=[row[0] for row in events['START'] if '--_run' in row[1] and '-s OpenWBOWeighted' in row[1]]
            native=events['NATIVE_COMMAND']; selected=events['SELECT']
            r.update(native_launches=len(native),weighted_selected=bool(selected),child_wait=[v[1] for v in events['WAIT']])
            need(all(Path(z[1]).name=='open-wbo' for z in native),'unexpected backend executable')
            need(not native or selected,'unverified solver')
        if a=='S':
            events_s=[json.loads(x) for x in (path/'tree-events.jsonl').read_text().splitlines()] if (path/'tree-events.jsonl').exists() else []
            details['events']=events_s
            need('Error in sitecustomize' not in logs and not any(x[1]=='CAPTURE_ERROR' for x in events_s),'S capture')
        if any(x in logs for x in ('ModuleNotFoundError','NoClassDefFoundError','UnsatisfiedLinkError','Cannot find static library','Error opening zip file','Error in sitecustomize','No module named','Could not find or load main class')):
            raise ValueError('dependency or runtime binding')
        if p['memory_events'].get('oom_kill',0) or 'OutOfMemoryError' in logs or 'MemoryError' in errors:
            return finish('OOM','kernel memory event or native memory exception')
        if p['wall_ns']>BUDGET or (p['watchdog_ns'] and not matched):
            return finish('TIMEOUT','external deadline')
        if 'StackOverflowError' in logs or 'RecursionError' in errors: return finish('STACK_OVERFLOW','native recursion')
        if 'CapacityExceededException' in logs or 'Translation capacity' in logs or 'capacity exceeded' in logs.lower() or 'universe is too large' in logs.lower():
            return finish('TRANSLATION_CAPACITY','native representation limit')
        if rc and not matched and a!='M': return finish('CRASH','exit '+str(rc))
        ast=None; graph=None; explicit=None; report=True
        if a=='M':
            d=path/'native'
            if not ((d/'result.json').is_file() and (d/'end.json').is_file()):
                return finish('CRASH' if rc else 'INVALID_OUTPUT','missing root terminal protocol')
            end=load(d/'end.json'); obj=load(d/'result.json')
            need(end['closed'] is True and all(end[k]==sha(d/file) for k,file in [('resultHash','result.json'),('eventsHash','events.jsonl'),('intentHash','intent.jsonl')]),'M terminal hashes')
            need(obj['sourceHash']==sha(d/'input.trace')==v['sha'] and obj['requestHash']==sha(d/'request.json'),'M input binding')
            need(load(d/'request.json')==dict(schema=1,trace='original.trace',B=v['s']),'M envelope')
            details.update(status=obj['status'],diagnostic=obj['diagnostic'],internal_ns=obj['elapsedNs'],closed=end)
            r['returned_scope']=obj.get('effectiveScope')
            if obj['status'] not in ('OPTIMAL','UNSAT'):
                return finish({'CAPACITY':'TRANSLATION_CAPACITY','TIMEOUT':'TIMEOUT','UNKNOWN':'UNKNOWN'}.get(obj['status'],'CRASH'),
                              str(obj['status'])+' '+str(obj['diagnostic'])[:400])
            need(not rc and obj['uncovered']==[] and obj['domain']=='COMPLETE@final-scope' and obj['effectiveScope']==m['final_scope'] and obj['B']==v['s'],'M unbound final claim')
            summary=json.loads(output.strip().splitlines()[-1])
            need(all(summary[key]==obj[key] for key in ['status','objective','diagnostic','elapsedNs']),'M stdout mismatch')
            r['claim']=obj['status']
            if obj['status']=='UNSAT':
                need(obj['witness'] is None and obj['objective'] is None,'M contradictory UNSAT')
                return finish('UNSAT')
            graph=obj['witness']; r['native_vector']=obj['objective']
            dirs=['MAX','MIN'] if v['objective']=='maxR_minE' else ['MIN']
            report=(obj['directions']==dirs and len(dirs)==len(obj['objective']) and
                    obj['gains']==[x if k=='MAX' else -x for k,x in zip(dirs,obj['objective'])])
        if a=='A':
            need(len(children)==1 and len(events['WAIT'])==1,'missing JVM record')
            if events['WAIT'][0][1]!='0': return finish('CRASH','solver JVM exited '+events['WAIT'][0][1])
            lines=[x for x in output.splitlines() if x.startswith('/input/original.trace,')]
            if len(lines)!=1: return finish('INVALID_OUTPUT','missing unique CSV terminal')
            row=next(csv.reader(lines)); details['native_csv']=row
            need(len(row)>=9 and list(map(int,row[1:5]))==[m['npos'],m['nneg'],m['q'],m['n']],'A input binding')
            if row[-2]=='TO': return finish('TIMEOUT','native timer')
            if row[-1]=='-':
                return finish('CRASH' if 'ERR:' in lines[0] else 'INVALID_OUTPUT',lines[0].split('ERR:')[-1][:350])
            if row[-1]=='UNSAT': return finish('UNSAT','native search exhausted')
            need(selected and native and (path/'graph.tsv').exists(),'missing backend or graph')
            need(all(x[0]==children[0] for x in native+selected),'backend outside child')
            graph,ids,scope,pid=graph_a(path/'graph.tsv',v); details['actual_ids']=ids
            need(pid==children[0],'wrong exporting JVM')
            ast=formula(row[8]); r['returned_scope']=scope
        if a=='F':
            if matched: ast=formula(load(base/'match.json')['prefix'])
            else:
                if not (path/'returned.json').exists(): return finish('INVALID_OUTPUT','no native return')
                ret=load(path/'returned.json'); details['returned']=ret
                need(ret['bound']==2**int(v['depth'])+v['n'],'F bound')
                if t['track']=='constrained': return finish('NO_HIT_EXHAUSTED','exhausted')
                if not ret['count']: return finish('UNKNOWN','empty SAT result')
                need(ret['count']==len(ret['results'])==1,'not a single return')
                ast=formula(ret['results'][0])
        if a=='S':
            need(any(x[1:]==['ENTER','check_existence_tree'] for x in events_s),'missing tree CLI')
            if 'tree algorithm - without optimizations' not in output: raise ValueError('S nondefault')
            unwind=[x[-1] for x in events_s if x[1]=='UNWIND']
            if unwind:
                what=unwind[0]
                return finish('OOM' if 'MemoryError' in what else 'STACK_OVERFLOW' if 'RecursionError' in what else 'CRASH',what[:350])
            if not (path/'tree.json').exists():
                return finish('UNSAT' if 'UNSAT' in output else 'UNKNOWN','no completed tree')
            need(any(x[1]=='EXPORTED' for x in events_s),'partial S capture')
            ast,explicit=tree_s(load(path/'tree.json'),m['from_s'])
        result=assess(src,graph,ast) if graph is not None else interpret(src,ast,explicit)
        details['concrete']=result
        if ast is None: ast=result.get('root_ast')
        need(ast is not None,'missing ordered term')
        hit=ast in {formula(f) for f in src['expected']} if t['track']=='constrained' else None
        if a=='F' and t['track']=='constrained': need(hit and matched,'nonmatching enumeration')
        if a=='M':
            r['reported_value_matches']=r['native_vector']==result.get('vector')
            report=report and r['reported_value_matches']
        report=bool(report and result.get('print_match',True))
        reason=result.get('violation',{}).get('kind') or (None if report else 'native report mismatch')
        r.update(delivered=True,source_valid=result['source_valid'],report_ok=report,expected_hit=hit,recomputed_vector=result.get('vector'),
                 witness_sha256=digest(result['witness']) if result.get('witness') else None)
        return finish('EXPECTED_STOP' if matched else 'OK',reason)
    except Exception as e:
        r.update(protocol_ok=False,capture_ok=False)
        details['exception']=traceback.format_exc()
        return finish('CAPTURE_ERROR',str(e)[:400])

def minimal(r):
    if not r['protocol_ok'] or r['claim'] not in ('OPTIMAL','UNSAT'): return
    if r['claim']=='OPTIMAL' and not (r['source_valid'] and r['report_ok']): return
    return dict(task_id=r['task_id'],original_sha256=r['original_sha256'],m_slot=r['slot_id'],kind=r['claim'],
                threshold=r['recomputed_vector'],witness_sha256=r.get('witness_sha256'))

def judgment(t,r,base=None):
    src,m=origin(t); q=dict(**t,answer='NOT_RUN',check_count=0,reason=None,evidence='checks/'+t['check_id']+'/index.json',
         claim=r['claim'],native_vector=r['native_vector'],recomputed_vector=r['recomputed_vector'],better_vector=None,
         symbolic_bound=None,query_sha256=None,counterexample_verified=False)
    detail={}
    def done(st,why=None):
        q.update(rq1_status=st,reason=why)
        return q,detail
    if not r['protocol_ok']: return done('UNRESOLVED',r['validation_reason'])
    if r['claim']=='NONE': return done('NO_CLAIM',r['termination'])
    if r['claim']!='UNSAT':
        if not r['source_valid']: return done('INVALID_WITNESS',r['validation_reason'])
        if not r['report_ok']: return done('VALUE_MISMATCH',r['validation_reason'])
        if r['claim']=='FEASIBLE': return done('FEASIBLE_ONLY')
    p=load(base/'receipt.json'); receipt(p,t,m); d=base/'out'
    need(load(base/'claim.json')==minimal(r),'claim provenance')
    state=load(d/'progress.json') if (d/'progress.json').exists() else {}
    detail.update(state=state); q.update(answer='ERROR',check_count=state.get('check_count',0),symbolic_bound=state.get('m'),query_sha256=state.get('query_sha256'),
        wall_ns=p['wall_ns'],stage=state.get('stage'),start_ns=p['start_ns'],cleanup_ns=p['cleanup_ns'],boot_id=p['boot_id'])
    if q['query_sha256']:
        with gzip.open(d/'query.smt2.gz','rb') as f:
            h=hashlib.sha256()
            for block in iter(lambda:f.read(1048576),b''): h.update(block)
        need(h.hexdigest()==q['query_sha256'],'query hash')
    if p['memory_events'].get('oom_kill',0): return done('UNRESOLVED','OOM')
    if p['wall_ns']>BUDGET or p['watchdog_ns'] or state.get('failure_type')=='TimeoutError':
        q['answer']='TIMEOUT'; return done('UNRESOLVED','deadline during '+str(q['stage']))
    if p['exit_code']!=0 or not (d/'answer.json').exists(): return done('UNRESOLVED',state.get('failure','no closed response'))
    need(state==load(d/'answer.json') and q['check_count']==1 and q['query_sha256'] and state['stage']=='done','query response')
    need(state['inventory']==m['inventory'] and state['input_sha256']==t['original_sha256'] and state['m_slot']==t['m_slot']
        and state['claim_kind']==r['claim'] and state['threshold']==r['recomputed_vector'] and state['objective']==t['objective'],'oracle binding')
    q['answer']=state['status']; opt=r['claim']=='OPTIMAL'
    if state['status']=='UNKNOWN': return done('UNRESOLVED',state['reason_unknown'])
    if state['status']=='UNSAT': return done('OPT_CONFIRMED' if opt else 'UNSAT_CONFIRMED')
    need(state['status']=='SAT','unknown status')
    test=assess(src,load(d/'counterexample.json')); detail['counterexample']=test
    if not test['source_valid']: return done('UNRESOLVED','SAT graph violates source')
    cand=test['vector']; old=r['recomputed_vector']; q['better_vector']=cand
    if opt and not ((len(old)==1 and cand[0]<old[0]) or (len(old)==2 and (-cand[0],cand[1])<(-old[0],old[1]))):
        return done('UNRESOLVED','SAT model not better')
    q['counterexample_verified']=True
    return done('BETTER_FOUND' if opt else 'FALSE_UNSAT')
