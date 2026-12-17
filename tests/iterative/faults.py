"""Minimal failures with an honest neighbor for each corrupted property."""
from pathlib import Path
import sys, json, shutil, os
from unittest.mock import patch
from audit5 import certificate as ck
from audit5.source import Invalid
from release import search as s
from release import domain
from release.backends import MissingDecision

d=Path(sys.argv[1]);d.mkdir()
old='--old' in sys.argv
def save(p,x):p.write_text(json.dumps(x)+'\n')
def read(p):return json.loads(p.read_bytes())
def lines(p):return [json.loads(x) for x in p.read_bytes().splitlines()]
def persist(p,rows):p.write_text(''.join(json.dumps(r)+'\n' for r in rows))
def file(name,body,ops='F,G',q=1):
    f=d/(name+'.trace')
    f.write_text(f'1::0---0::0---{ops}---[{q}]------'+body)
    return f

def check(req,path,o,timeout=120000):
    return ck.verify(req,path,config=o,timeout_ms=timeout)
def pair(req,path,o,reason):
    try:check(req,path,o)
    except Invalid as ex: verdict=str(ex)
    else:verdict='accepted'
    print(path.name,reason,verdict)
    assert verdict==('accepted' if old else reason)
def guard():
    t=s.config(engine='tiny',search='full')
    f=file('input','fact {some F}')
    base=d/'base'
    row=s.solve(f,base,t)
    assert row['status']=='OPTIMAL'
    print('control tiny',row['actualCalls'])
    v=check(f,base,t)
    pair(base/'input.trace',base,t,'external request')
    # A returned dictionary is caller-owned. Mutating it must not affect any future check.
    v['histograms'][0]['10']=77
    try:check(f,base,t)
    except Invalid as ex: answer=str(ex)
    else:answer='accepted'
    print('second independent enumeration',answer)
    assert answer==('enumeration' if old else 'accepted')
    if old:ck.all_graphs.cache_clear()
    for k,reason in [('clock','round time span'),('round','elapsed time coverage'),('budget','decision deadline')]:
        p=d/k;shutil.copytree(base,p)
        z=read(p/'result.json')
        if k=='clock':
            seq=lines(p/'events.jsonl')
            seq[-1]['atNs']+=z['elapsedNs']+1
            persist(p/'events.jsonl',seq)
        else:
            r=z['scopes'][0]['rounds'][0]
            r['elapsedNs']=z['elapsedNs']+1 if k=='round' else 121000000000
            if k=='budget':z['elapsedNs']=r['elapsedNs']
            save(p/'scope-2/round-0/result.json',r)
            save(p/'result.json',z)
        pair(f,p,t,reason)
        assert check(f,base,t)['status']=='OPTIMAL'
    static=file('static','fact {root in F root in G}')
    guide=s.config(search='guided')
    path=d/'shape'
    z=s.solve(static,path,guide)
    assert z['certificate']=='STATIC_UNSAT' and check(static,path,guide)['calls']==0
    z['scopes'][0]['rounds']={}
    save(path/'result.json',z)
    pair(static,path,guide,'rounds array')
    if not old:
        z['scopes'][0]['rounds']=[]
        save(path/'result.json',z)
        assert check(static,path,guide)['calls']==0

class Fault:
    def __init__(self,mode):self.mode=mode
    def execute(self,model,deadline):
        ans=dict(status='UNSAT',assignment=[],translateNs=0,solveNs=0,frames=[0,0],session='fresh')
        if self.mode=='negative':ans['assignment']=[2]
        if self.mode=='cost':ans['solveNs']=-1
        if self.mode=='bool':ans['translateNs']=False
        if self.mode=='frame':ans['frames']=[0,False]
        if self.mode=='short':del ans['solveNs']
        if self.mode=='unknown':ans['status']='UNKNOWN'
        if self.mode=='spoof':raise MissingDecision("UNSAT","interrupted")
        if self.mode=='timeout':raise MissingDecision("TIMEOUT","interrupted")
        return ans

def faults():
    f=file('force','fact {some F}')
    o=s.config(search='full')
    for k in ['negative','cost','bool','frame','short','unknown','spoof','timeout']:
        path=d/k
        z=s.solve(f,path,o,worker=Fault(k))
        events=[r['event'] for r in lines(path/'events.jsonl')]
        print(k,z['status'],z['actualCalls'],z['completedCalls'],z['lastRoundCalls'],events)
        if old:
            assert z['status']=={'short':'BACKEND_ERROR','unknown':'UNKNOWN','timeout':'TIMEOUT'}.get(k,'UNSAT')
            if k=='short':assert events==['START','RETURN','FAILURE']
            if k=='timeout':assert z['lastRoundCalls']==0
        else:
            assert z['status']=={'unknown':'UNKNOWN','timeout':'TIMEOUT','spoof':'BACKEND_ERROR'}.get(k,'INVALID_MODEL')
            assert events==['START','FAILURE'] and z['certificate'] is None
            assert z['actualCalls']==z['lastRoundCalls']==1 and z['completedCalls']==0
            try:check(f,path,o)
            except Invalid as ex:assert str(ex)=='incomplete '+z['status'],ex
            else:raise AssertionError(k)
    for key in ('firstQuotient','sampleQuotient','reuse','stopRule','smtSession'):
        opts=s.config(**{key:''})
        try:s.validate(opts)
        except s.frontend.Rejected:ok=False
        else:ok=True
        print('explicit empty',key,ok)
        assert ok==old
    for i,(bad,ms) in enumerate([(s.config(engine='bad'),100),({},100),(o,None)]):
        try: r=s.solve(f,d/('invalid'+str(i)),bad,ms)
        except (KeyError,TypeError) as ex:
            print('option exception',type(ex).__name__)
            assert old
        else:
            assert not old and r['status']=='INVALID_INPUT' and r['actualCalls']==0
    p=s.frontend.compile_bytes(b'{"schema":1,"trace":"n","B":3}',b'1---0---prop---[2]------fact {root=x0}')
    # Expire exactly when the only candidate has been evaluated.
    now=[0]
    original=domain.verify
    def last(*a):
        result=original(*a)
        now[0]=1
        return result
    with patch('release.domain.time.monotonic',lambda:now[0]),patch.object(domain,'verify',last):
        try:domain.tiny(p,domain.allocate(p,3),'atlas-release',True,0,0.5)
        except TimeoutError:interrupted=True
        else:interrupted=False
    print('empty tail deadline',interrupted)
    assert interrupted!=old
if __name__=='__main__':
    guard()
    faults()
