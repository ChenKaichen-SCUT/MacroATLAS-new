import sys,os,time,json,hashlib,gzip,traceback
from pathlib import Path
now=time.monotonic_ns
out=Path('/out')
audit=(out/'access.jsonl').open('x',buffering=1)
files=set()
def trace(event,args):
    if event in ('open','import','ctypes.dlopen'):
        key=(event,str(args[0]),str(args[1]) if len(args)>1 and event=='open' else '')
        if key not in files:
            files.add(key); print(json.dumps(key),file=audit)
sys.addaudithook(trace)
def put(file,data):
    p=out/(file+'.new')
    with p.open('w') as f:
        json.dump(data,f,separators=(',',':')); f.write('\n'); f.flush(); os.fsync(f.fileno())
    p.replace(out/file)
state=dict(stage='initializing',check_count=0,parse_ns=None,build_ns=None,check_ns=None,reason_unknown=None)
def stage(key,**items):
    state.update(stage=key,**items); put('progress.json',state)
def run():
    stage('imports')
    import reader,encode,z3
    deadline=int(os.environ['DEADLINE_NS'])
    t=now()
    claim=json.loads(Path('/input/claim.json').read_text())
    assert set(claim)=={'task_id','original_sha256','m_slot','kind','threshold','witness_sha256'}
    stage('parse',input_sha256=claim['original_sha256'],m_slot=claim['m_slot'],task_id=claim['task_id'],
          claim_kind=claim['kind'],threshold=claim['threshold'],z3_version=z3.get_version_string())
    spec,clauses,ranks,ranges=reader.read(Path('/input/original.trace').read_bytes())
    assert spec['sha']==claim['original_sha256']
    m,why,p=encode.plan(spec,claim,ranks)
    buckets=encode.groups(spec)
    put('legend.json',encode.symbols(spec,m,buckets))
    put('spans.json',ranges)
    stage('encode',parse_ns=now()-t,inventory=reader.fingerprint(spec),objective=spec['objective'],
          n=spec['n'],q=spec['q'],s=spec['s'],c=spec['c'],C=spec['C'],enabled_caps=spec['caps'],
          m=m,shrink_reason=why,p=p,source_spans='spans.json',shape_to_rows='legend.json',
          contradiction='m below required identities' if m<spec['c'] else None)
    t=now()
    solver=z3.Solver()
    graph=encode.encode(spec,clauses,buckets,claim,m,solver)
    stage('serialize',build_ns=now()-t)
    text=(solver.sexpr()+'\n(check-sat)\n').encode()
    digest=hashlib.sha256(text).hexdigest()
    with gzip.open(out/'query.smt2.gz','xb',compresslevel=2) as f: f.write(text)
    del text
    stage('ready',query_sha256=digest)
    if deadline-now()<1000000: raise TimeoutError('serialization exhausted budget')
    left=(deadline-now())//1000000
    if left<1: raise TimeoutError('insufficient time')
    solver.set(timeout=left)
    stage('check',timeout_ms=left,check_count=1)
    t=now()
    if t+1000000>deadline:
        state['check_count']=0; raise TimeoutError('insufficient time to call check')
    answer=solver.check()
    elapsed=now()-t
    reason=solver.reason_unknown() if answer==z3.unknown else None
    stage('returned',status=str(answer).upper(),check_ns=elapsed,reason_unknown=reason)
    if answer==z3.sat:
        put('counterexample.json',graph.decode(solver.model()))
    elif answer!=z3.unsat and answer!=z3.unknown: raise ValueError('unexpected result')
    put('imports.json',{k:getattr(m,'__file__',None) for k,m in list(sys.modules.items())})
    stage('done',finished_ns=now())
    put('answer.json',state)
if __name__=='__main__':
    try: run()
    except BaseException as e:
        stage(state['stage'],failure=repr(e),failure_type=type(e).__name__)
        traceback.print_exc(); sys.exit(1)
