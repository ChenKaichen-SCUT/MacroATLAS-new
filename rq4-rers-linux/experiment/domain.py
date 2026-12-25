"""Tool-blind verdict. Only reads a minimal request and the original domain assets."""
from oracle import *
from linux_review import linux
import multiprocessing as mp
def resolve(job):
    permitted={'domain','unit','property','aps','formula','reverse'}
    assert set(job)==permitted
    f=frozen(job['formula']);names=job['aps'];unit=job['unit']
    assert leaves(f)<=set(names)
    if job['domain']=='RERS':
        init,props=from_smv(unit)
        assert init!='error'
        a=props[job['property']]
        return a,f,dot(unit),names
    assert job['domain']=='Linux'
    lin=linux(unit)
    assert sorted(names)==lin['public']
    return lin['phi'],replace(f,lin['signals']),None,lin['raw']
def decide(a,b,model,names,direction):
    x,y=(a,b) if direction=='false_reject' else (b,a)
    p=Product(model,names)
    q=p.decide(('&',x,('!',y)))
    if q['status']=='WITNESS':
        v,j=witness(q)
        q.update(reference=eval_at(a,v,j),candidate=eval_at(b,v,j))
        assert q['reference']!=q['candidate'] and q['reference']==(direction=='false_reject')
    return q
def direction(job,part,pipe,prepared):
    try:
        if prepared is None:prepared=resolve(job)
        q=decide(*prepared,part)
        pipe.send(q)
    except BaseException as ex:
        pipe.send(dict(status='UNKNOWN',reason=type(ex).__name__+' '+str(ex)[:200]))
    finally:pipe.close()
def timed(job,limit=60,prepared=None):
    ctx=mp.get_context('fork')
    order=['false_reject','false_accept']
    if job['reverse']:order.reverse()
    start=time.monotonic_ns();result={}
    for multiplier,part in enumerate(order,1):
        begin=time.monotonic_ns();end=start+int(limit*multiplier*5e8)
        r,s=ctx.Pipe(duplex=False)
        worker=ctx.Process(target=direction,args=(job,part,s,prepared))
        worker.start();s.close()
        try:
            q=r.recv() if r.poll(max(0,end-time.monotonic_ns())/1e9) else None
        except (EOFError,OSError):q=None
        finish=time.monotonic_ns()
        worker.join(timeout=min(0.05,max(0,end-finish)/1e9))
        if worker.is_alive():worker.kill();worker.join()
        r.close()
        if finish>=end or not q or worker.exitcode:
            q=dict(status='UNKNOWN',reason='deadline' if finish>=end else 'worker_exit')
        q.update(exit=worker.exitcode,started_ns=begin-start,answer_ns=finish-start,deadline_ns=end-start,elapsed_ns=finish-begin)
        result[part]=q
    return dict(order=order,directions=result,verdict=verdict(result),elapsed_ns=time.monotonic_ns()-start,limit_s=limit)
def verdict(results):
    s=[results.get(k,{}).get('status','UNKNOWN') for k in ('false_reject','false_accept')]
    return 'FAIL' if 'WITNESS' in s else 'PASS' if s==['EMPTY']*2 else 'UNKNOWN'
def replay(job,r,all_empty=True):
    a,b,model,names=resolve(job)
    assert r['verdict']==verdict(r['directions'])
    assert r['order']==(['false_accept','false_reject'] if job['reverse'] else ['false_reject','false_accept'])
    for i,k in enumerate(r['order'],1):
        q=r['directions'][k]
        if q['status']=='UNKNOWN':continue
        assert q['answer_ns']<q['deadline_ns']==r['limit_s']*i*500000000 and q['exit']==0
        x,y=(a,b) if k=='false_reject' else (b,a)
        assert q['formula']==infix(('&',x,('!',y)))
        if q['status']=='WITNESS':
            v,j=witness(q)
            assert q['aps']==sorted(names)
            if model:
                st,ev=walk(model[1],q['edges'],q['loop'])
                assert ev==q['events'] and st==q['states'] and j==2*q['loop']
                assert v==[{z}&set(names) for z in ev]
            assert q['first_wrong']==0 and q['reference']==eval_at(a,v,j) and q['candidate']==eval_at(b,v,j)
            assert eval_at(x,v,j) and not eval_at(y,v,j)
        if all_empty:
            check=decide(a,b,model,names,k)
            assert check['status']==q['status'] and check['product']==q['product']
    return True
if __name__=='__main__':
    import sys
    job=json.load(sys.stdin)
    print(json.dumps(timed(job),sort_keys=True,separators=(',',':')))
