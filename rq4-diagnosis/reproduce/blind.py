"""Tool-blind product adjudication. Runs in a guest with no learning process."""
from logic import *
import time, signal, traceback

def explicit(a,events,j):
    """Independent oracle via first-repeat orbits, without a fixed point."""
    n=len(events)
    def future(t):
        yield from range(t,n)
        yield from range(j,t)
    @lru_cache(None)
    def at(x,t):
        if isinstance(x,str):return x==events[t]
        op=x[0];l=x[1]
        if op=='!':return not at(l,t)
        if op=='X':return at(l,t+1 if t+1<n else j)
        if op=='G':return all(at(l,u) for u in future(t))
        if op=='F':return any(at(l,u) for u in future(t))
        r=x[2]
        if op=='&':return at(l,t) and at(r,t)
        if op=='|':return at(l,t) or at(r,t)
        if op=='->':return not at(l,t) or at(r,t)
        assert op=='U'
        for u in future(t):
            if at(r,u):return True
            if not at(l,u):return False
        return False
    return at(a,0)

def product_case(request):
    k=Model.__new__(Model)
    k.n,k.start,k.edges=request['model'];k.edges=list(map(tuple,k.edges))
    phi,psi=tup(request['ref']),tup(request['candidate'])
    aps=request['aps']
    assert set(atoms(phi)+atoms(psi))<=set(aps)
    p=Products(k,aps)
    res={}
    for direction,a,b in [('false_accept',psi,phi),('false_reject',phi,psi)]:
        proof=p.test('('+infix(a)+') & !('+infix(b)+')')
        if proof['exists']:
            st,ev=k.walk(proof['edges'],proof['loop'])
            j=2*proof['loop']
            assert explicit(a,ev,j) and not explicit(b,ev,j)
            assert val(a,ev,j) and not val(b,ev,j)
            proof.update(first_wrong_position=0,states=st,events=ev,event_loop=j,reference=explicit(phi,ev,j),candidate=explicit(psi,ev,j),
                         projected=[''.join('1' if e==x else '0' for x in aps) for e in ev])
        res[direction]=proof
        yield direction,proof

def adjudicate(r):
    import multiprocessing as mp
    def worker(conn):
        try:
            for pair in product_case(r):conn.send(pair)
            conn.send(None)
        except Exception:conn.send(('error',traceback.format_exc()))
        finally:conn.close()
    ctx=mp.get_context('fork')
    recv,send=ctx.Pipe(False)
    proc=ctx.Process(target=worker,args=(send,))
    answers={};last=0;error=None;begin=time.monotonic_ns()
    proc.start();send.close()
    while True:
        left=60-(time.monotonic_ns()-begin)/1e9
        if left<=0 or not recv.poll(left):break
        try:msg=recv.recv()
        except EOFError:break
        if not msg or time.monotonic_ns()-begin>=60000000000:break
        key,item=msg
        if key=='error':error=hashlib.sha256(item.encode()).hexdigest();break
        last=(time.monotonic_ns()-begin)/1e9
        if last>=60:break
        answers[key]=item
    elapsed=(time.monotonic_ns()-begin)/1e9
    proc.join(.05)
    if proc.is_alive():proc.kill();proc.join()
    if proc.exitcode and not error:error='exit '+str(proc.exitcode)
    verdict='FAIL' if any(v['exists'] for v in answers.values()) else ('PASS' if len(answers)==2 else 'UNKNOWN')
    return dict(products=answers,verdict=verdict,check_s=last if verdict!='UNKNOWN' else elapsed,worker_s=elapsed,error=error,spot=spot.version())
if __name__=='__main__':
    for f in sorted(Path('/batch').glob('*.case')):
        verdict=adjudicate(json.loads(f.read_text()))
        save('/runs/'+f.stem+'.json',verdict)
        print(f.stem,verdict['verdict'],verdict['check_s'],flush=True)
    print('BLIND_DONE',flush=True)
