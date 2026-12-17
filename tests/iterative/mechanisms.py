"""Constrained micro-decisions only. One row per invocation and separate counters."""
import json, os, sys
from pathlib import Path
from unittest.mock import patch
from release import search as s
from audit5.certificate import verify
from audit5.source import Invalid
d,kit,old=map(Path,sys.argv[1:4])
d.mkdir()
src=d/'inputs';src.mkdir()
def fixture(key,ops,q,body,annotation=''):
    f=src/(key+'.trace')
    f.write_text(f'1::0---0::0---{ops}---[{q}]---{annotation}---'+body)
    return f
def get(path):return json.loads(path.read_bytes())
def stream(path):
    return [json.loads(x) for x in path.read_bytes().splitlines()] if path.is_file() else []
worker=s.Alloy(d/'jvm.log')
def run(key,f,obj,*,status=None,backend=None,**args):
    opts=s.config(**args)
    target=d/key
    a=s.solve(f,target,opts,worker=backend if backend is not None else worker)
    assertion=status or ('UNSAT' if obj is None else 'OPTIMAL' if obj else 'SAT')
    assert a['status']==assertion and a['objective']==obj,(key,a.get('status'),a.get('diagnostic'))
    events=stream(target/'events.jsonl')
    ctr=stream(target/'enumeration.jsonl')
    assert sum(h['event']=='START' for h in events)==a['actualCalls']
    assert sum(h['event']=='RETURN' for h in events)==a['completedCalls']
    assert sum(h['event']=='START' for h in ctr)==a['controlCalls']
    try:
        v=verify(f,target,True,config=opts,timeout_ms=120000)
    except Invalid as exc:
        assert status in ('CAPACITY','TIMEOUT','INVALID_MODEL','UNKNOWN') and str(exc)=='incomplete '+status,(key,exc)
        assert not a['certificate']
        v=dict(proofLevel='incomplete',deltas=[])
    else:
        assert v['proofLevel']=='source-enumerated' and v['verificationScope']=='external-invocation'
        assert v['calls']==sum(t['actualCalls'] for scope in a['scopes'] for t in scope['rounds'])==a['actualCalls']
    path=next(target.glob('scope-*/representative-proof.json'),None)
    out=dict(case=key,input=f.name,options=opts,status=a['status'],objective=obj,grade=v['proofLevel'],
             actual=a['actualCalls'],completed=a['completedCalls'],control=a['controlCalls'],
             rounds=[[z['request'],z['b'],z['method'],z['locked'],z['certificate'],z['actualCalls']]
                     for b in a['scopes'] for z in b['rounds']],
             decisions=[e['status'] for e in events if e['event']=='RETURN'])
    if path:
        b=get(path)
        out.update(width=a['scopes'][0]['width'],exterior=b['exterior'],
                   sizes=[b[k] for k in ('raw','globalCount','sampleCount')],
                   mapping=[[z['word'],z['globalWord'],z['representative']] for z in b['records']])
    print(json.dumps(out),flush=True)
    return a,out

def main():
    multi=kit/'R6/evidence/micro/cases/MultiAnchor.trace'
    for u,v in [('off','off'),('on','off'),('off','on'),('on','on')]:
        z,x=run('quot-'+u+v,multi,[3],search='guided',firstQuotient=u,sampleQuotient=v,blockWidth='3')
        assert x['width']==3 and z['witness']['nodes'][z['witness']['names']['A']]==['G',[0]]
        raw,g,h=x['sizes']
        assert (raw>g)==(u=='on') and (g>h)==(v=='on')
        assert (['G'] in x['exterior'])==(v=='on')
    for w,c in [('1','classic'),('3','profile')]:
        z,x=run('isolated-'+w,multi,[3],search='guided',blockWidth=w,timeCircuit=c)
        assert x['width']==int(w) and z['witness']['nodes'][z['witness']['names']['A']]==['G',[0]]
    anchor=kit/'R6/evidence/micro/cases/Anchor.trace'
    z,x=run('named',anchor,[1],search='guided')
    assert z['formula']=='G(x0)' and not z['regions']['unary'][0]['private']
    for case,engine in [('AliasPort','atlas-b'),('AliasPair','macro')]:
        z,_=run(case,old/'cases'/(case+'.json'),[1,1],engine=engine,search='full')
        assert z['witness']['names']['A']==z['witness']['names']['B']
    z,_=run('choice',kit/'R6/fixtures/ChoiceJson.json',[2,4],engine='smt',search='full',smtSession='incremental')
    assert z['witness']['nodes'][z['witness']['names']['A']][1]==[1]
    zero=fixture('zero','F,G',0,'fact {root=x0}')
    run('zero-release',zero,None,search='full')
    run('zero-paper',zero,[0],search='full',semantics='atlas-paper-cost')
    run('zero-feasible',zero,[],findAny=True,engine='tiny')
    # Prefix 0 cannot choose an And root. F can supply the one exterior edge.
    # Prefix 1 can choose And(x0,x0). Cost 1 is attained. At 2 there is no
    # better vector. The two priority indicators are mutually exclusive.
    gap=fixture('gap','F,&',2,'fact { root=x0 or root in And } soft[2] fact {root in And} soft[1] fact {root=x0}')
    for b in range(3):
        z,_=run('fixed-'+str(b),gap,[0,1,1] if b==0 else [1,0,1],search='fixed',b=b)
        assert z['domain']=='PREFIX@final-scope'
    for strategy in ['full','adaptive','guided']:
        z,x=run(strategy,gap,[1,0,1],search=strategy)
        for _,b,method,locks,stop,calls in x['rounds']:
            if method!='INHERIT':
                assert locks==([0,1,-1] if b==0 else [1,0,-1])
        if strategy=='guided':assert [r[2] for r in x['rounds']]==['FRESH','IMPROVE','INHERIT']
    _,x=run('jump',gap,[1,0,1],search='guided',stride=2)
    assert [r[1:3] for r in x['rounds']]==[[0,'FRESH'],[2,'IMPROVE']]
    early=fixture('early','F,&',2,'fact {root=x0}')
    z,x=run('early',early,[1],search='guided')
    assert z['b']==0 and z['certificate']=='BOUND'
    local=fixture('local','F,G',3,'fact { #subNodes[root]=4 }','G(G(G(x0)))')
    z,x=run('sequence',local,[3],search='guided',scopePolicy='first-sat',expected=True,blockWidth='3')
    assert z['scopeSequence']==[3,4] and z['controlCalls']==2 and z['expectation']['status']=='HIT'
    assert z['formula']!='G(G(G(x0)))'
    for var in ['MACROATLAS_MATRIX_BYTES','MACROATLAS_GATE_LIMIT']:
        with patch.dict(os.environ,{var:'1'}):
            z,_=run(var,anchor,None,status='CAPACITY')
            assert not z['actualCalls']
    z,_=run('restored',anchor,[1])
    assert z['actualCalls']>0
    class Fault:
        def __init__(self,limit):self.n=0;self.limit=limit
        def execute(self,f,deadline):
            self.n+=1
            if self.n>self.limit:raise s.MissingDecision('TIMEOUT','partial round')
            return worker.execute(f,deadline)
    completed=get(d/'guided/result.json')['scopes'][0]['rounds'][0]['actualCalls']
    z,_=run('partial',gap,None,search='guided',status='TIMEOUT',backend=Fault(completed))
    assert z['actualCalls']==completed+1 and z['completedCalls']==completed and z['lastRoundCalls']==1
    original=s.Run.decide
    def wrong_key(run,*args,**kw):
        if run.cached:run.cached=('not this program',run.cached[1])
        return original(run,*args,**kw)
    with patch.object(s.Run,'decide',wrong_key):
        z,_=run('stale',gap,None,search='guided',status='INVALID_MODEL')
        assert z['actualCalls']==1 and 'contaminated catalog' in z['diagnostic']
    with patch.object(s,'tiny',side_effect=TimeoutError('expected interrupted')):
        z,_=run('partial-text',anchor,None,search='full',expected=True,status='TIMEOUT')
        assert z['controlCalls']==1 and z['actualCalls']>0 and z['actualCalls']==z['completedCalls']
try:
    main()
finally:
    worker.close()
