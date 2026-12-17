"""B only. Instantiate after snapshot freeze. No debugging inputs from the first pass."""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json,sys,io
from audit5 import certificate as ck
from audit5.source import Invalid,Outside,read_bytes,verify_graph
import verify_source_certificate as cli
from release import frontend as fe,domain as dm,encoding as en,blocks as bl,search as s

key,d=sys.argv[1],Path(sys.argv[2])
assert len(key)==64 and int(key,16)>0 and __debug__
d.mkdir()
def salt(group):
    return int(sha256(f'{key}/B/{group}'.encode()).hexdigest()[:12],16)
def log(category,**fields):
    print(json.dumps(dict(category=category,seed=salt(category),**fields)),flush=True)
def sample(name,text,q,ops='F,G',**kw):
    payload=f'1---0---{ops}---[{q}]------{text}'.encode()
    (d/(name+'.trace')).write_bytes(payload)
    raw=json.dumps(dict(schema=1,B=1+q,trace=name+'.trace',**kw)).encode()
    (d/(name+'.json')).write_bytes(raw)
    return raw,payload
def fixed(args,g):
    a=fe.compile_bytes(*args)
    b=read_bytes(*args)
    assert a==b
    v=dm.verify(a,dm.allocate(a,a['B']),g,'atlas-release',True,True)
    w=verify_graph(b,b['B'],g)
    assert all(v[k]==x for k,x in w.items())
    return a,v
def expect(thunk,reason):
    try:thunk()
    except Invalid as ex:
        assert reason==str(ex),(reason,ex)
        return reason
    raise AssertionError(reason)
def load(p):return json.loads(p.read_bytes())
def save(p,z):p.write_text(json.dumps(z)+'\n')
def rows(p):return [json.loads(x) for x in p.read_text().splitlines()]
def journal(p,z):p.write_text(''.join(json.dumps(x)+'\n' for x in z))

# New syntax composition with one empty type, an implicit sibling conjunct,
# a negated equality containing a comparison, and a conditional set score.
rank=5+salt(1)%137
a,b=('G','F') if salt(1)&1 else ('F','G')
g=dict(nodes=[['x0',[]],[a,[0]]],root=1,names={})
text=f'''fact {{ all root:{b} | root=x0 and some {b}
    true != ! /* {rank} */ some {a} = some root
    (some {a} => maxsome[{rank}] root else minsome[{rank}] {b}) }}'''
p,v=fixed(sample('scope',text,1),g)
assert v['structural'] and v['objective']==[1,1] and v['components']==[[rank,1,1],[rank,-1,0],[0,-1,1]]
assert not fixed(sample('close',text.replace('and some '+b,'some '+b),1),g)[1]['structural']
log(1,objective=v['objective'],components=v['components'],implicitSibling=False,tree=p['facts'])
# Independent set oracle. Both the owner and the endpoint have an alias.
c='And' if salt(2)%2 else 'Until'
ops='F,G,'+('&' if c=='And' else 'U')
txt=f'''one sig A extends {c} {{}} one sig A2 extends A {{}}
one sig T extends {a} {{}} one sig T2 extends T {{}}
fact {{ root=A2 root.l=T root.r=T2 }} soft[{rank}] fact {{one T and no {b}}}'''
gs=dict(nodes=[['x0',[]],[a,[0]],[c,[1,1]]],root=2,names=dict(A=2,A2=2,T=1,T2=1,O=None))
links=[['A','T'],['A2','T2'],['T','x0'],['O','T']]
ports=[['A','R','T'],['A2','L','T2'],['A2','L','T'],['T2','C','x0']]
goals=[dict(kind='retain-ports',items=ports),dict(kind='retain-pairs',items=links),dict(kind='min-size')]
p,v=fixed(sample('aliases',txt,2,ops,objectives=goals,optional={'O':b}),gs)
assert v['objective']==[3,2,3,2,2] and v['structural']
log(2,labels=[a,c],objective=v['objective'],pairs=[[2,1],[1,0]],roles=3)
# External negation targets a named G, below a two-letter private segment.
p,v=fixed(sample('cut','one sig A extends G {} fact { root.l.l=A Neg.l=A #subNodes[root]=4 }',4,'F,G,!'),
          dict(nodes=[['x0',[]],['G',[0]],[a,[1]],[b,[2]],['Neg',[1]]],root=3,names={'A':1}))
o=s.config(blockWidth='2',timeCircuit='profile')
alloc=dm.allocate(p,5)
plan=bl.analyze(p,alloc,o)
book=bl.catalog(p,plan)
rep=next(t['representative'] for t in book['records'] if t['word']==(b,a))
assert rep==('F','F') and ('G',) in book['exterior'] and plan['positional']==['Neg']
m=en.construct(p,alloc,o,plan,book)
chosen=['root/3','identity/A/1','block/1/G','block/3/F,F','block/4/Neg','port/1/l/0','port/2/l/1','port/4/l/1']
graph,z=en.recover(m,alloc,{m.c.inputs[k] for k in chosen})
region=bl.regions(graph,v,chosen,plan,book)
assert region['crossings']==[1] and region['private']==2 and z['objective']==v['objective']==[4]
assert graph['nodes'][1][0]=='G'
log(3,slots=chosen,crossing=region['crossings'],private=region['private'],original=[b,a],objective=z['objective'])

# Independent absolute times. Share U(a,b) below and beside another Until.
def until(x,y,j):
    def at(t):return t if t<len(x) else j+(t-j)%(len(x)-j)
    return [any(y[at(t)] and all(x[at(k)] for k in range(i,t))
                for t in range(i,i+2*len(x))) for i in range(len(x))]
n=4+salt(4)%3
inputs=[('1'*(n-1)+'0','0'*(n-1)+'1',n-3),('10','00',1),('0','1',0)]
actual=[]
for left,right,j in inputs:
    x,y=([v=='1' for v in s0] for s0 in (left,right))
    u=until(x,y,j)
    h=until(u,x,j)
    v=until(h,u,j)
    first=dm.pulse('Until',x,y,j)
    second=dm.pulse('Until',first,x,j)
    third=dm.pulse('Until',second,first,j)
    assert (first,second,third)==(u,h,v)
    actual.append([left,right,j,u,h,v])
assert actual[0][-1][0] and not any(actual[1][-1]) and actual[2][-1]==[True]
log(4,vectors=actual)
# At k=0 the unique cheapest root type is G. The best binary root must
# have a G child and costs >=2. U(G(x0),G(x0)) attains 2, losing the low rank.
hi=7+salt(5)%101
text=f'''fact {{root in G or root in Until
    root in Until => root.l in G}}
soft[{hi}] fact {{root in Until}}
soft[3] fact {{no (Until & subNodes[root])}}'''
sample('input',text,2,'G,U')
req=d/'input.trace';run=d/'learn'
cfg=s.config(search='guided',blockWidth='2',timeCircuit='profile')
z=s.solve(req,run,cfg)
def verify(**kw):
    return ck.verify(kw.pop('request',req),run,True,config=kw.pop('config',cfg),timeout_ms=kw.pop('ms',120000),**kw)
v=verify()
rounds=z['scopes'][0]['rounds']
assert [v0['candidate']['values']['objective'] for v0 in rounds]==[[0,1,1],[1,0,2],[1,0,2]]
assert v['deltas']==['IMPROVE','INHERIT']
log(5,calls=z['actualCalls'],objective=z['objective'],deltas=v['deltas'],locks=[r['locked'] for r in rounds])
loss=[expect(lambda:verify(config=dict(cfg,semantics='atlas-paper-cost')),'requested options'),
      expect(lambda:verify(ms=80000+salt(6)%1000),'requested timeout'),
      expect(lambda:verify(request=run/'input.trace'),'external request'),
      expect(lambda:verify(replay=lambda *_:1.0),'replay disagreement')]
other=load(d/'input.json')
save(d/'input.json',dict(other,objectives=[dict(kind='min-count',op='G')]))
loss.append(expect(lambda:verify(request=d/'input.json'),'envelope'))
v['histograms'][0].clear()
assert verify()['histograms'][0]
events=run/'events.jsonl'
before=events.read_bytes()
ev=rows(events)
ev[1]['atNs']=ev[0]['atNs']
assert ev[1]['solveNs']+ev[1]['translateNs']>0
journal(events,ev)
loss.append(expect(verify,'backend duration'))
events.write_bytes(before)
# New probe: still fit between raw events, but leave too little slack
# for the adjacent verification and compilation.
a0,middle,a2=rounds
prev=rows(run/'scope-3/round-0/queries.jsonl')[-1]
bound=ev[2*(a2['firstCall']-1)]
edge=rows(events)[2*a0['lastCall']-1]
slot=bound['atNs']-edge['atNs']-prev['verifyNs']-bound['compileNs']
assert middle['elapsedNs']<=slot and prev['verifyNs']+bound['compileNs']>0
mirror=run/'scope-3/round-1/result.json'
previous=(mirror.read_bytes(),(run/'result.json').read_bytes())
middle['elapsedNs']=slot+1
save(mirror,middle)
save(run/'result.json',z)
loss.append(expect(verify,'round overlap'))
mirror.write_bytes(previous[0])
(run/'result.json').write_bytes(previous[1])
assert verify()['status']=='OPTIMAL'
log(6,rejections=loss,pool='fresh counts')
# Extra diagnostics never used to choose a repair.
invalid=[('arity','pred q[x:F] {true} fact {q[univ,none]}'),
         ('mixed','fact { #F >= not some Trace }'),('atom','fact {F <: no lasso}')]
for name,body in invalid:
    args=sample(name,body,1)
    try:fe.compile_bytes(*args)
    except fe.Rejected as err:assert err.status=='INVALID_INPUT'
    else:raise AssertionError(body)
    try:read_bytes(*args)
    except Invalid as err:assert not isinstance(err,Outside)
    else:raise AssertionError(body)
bad=d/'arity.trace';badout=d/'bad'
tiny=s.config(engine='tiny')
assert s.solve(bad,badout,tiny)['status']=='INVALID_INPUT'
assert ck.verify(bad,badout,config=tiny)['proofLevel']=='source-rejection'
k=badout/'request.json';k.rename(d/'held')
expect(lambda:ck.verify(bad,badout),'direct envelope presence')
(d/'held').rename(k)
r=load(badout/'result.json')
save(badout/'result.json',{k:v for k,v in r.items() if k not in ('protocol','semantics')})
try:cli.verify(bad,badout)
except (Invalid,KeyError):pass
else:raise AssertionError('L4 downgrade')
save(badout/'result.json',r)
assert ck.verify(bad,badout,config=tiny)['proofLevel']=='source-rejection'
save(d/'dir.json',dict(schema=1,B=2,trace='.'))
assert s.solve(d/'dir.json',d/'dirfail',tiny)['status']=='BACKEND_ERROR'
sample('static','fact {root=x0 root in F}',1)
f=d/'static.trace';target=d/'static-run'
r=s.solve(f,target,cfg)
assert ck.verify(f,target)['status']=='UNSAT' and not r['actualCalls']
r['scopes'][0]['rounds']=''
save(target/'result.json',r)
expect(lambda:ck.verify(f,target),'rounds array')
r['scopes'][0]['rounds']=[]
save(target/'result.json',r)
assert ck.verify(f,target)['status']=='UNSAT'
log(7,rejected=[name for name,_ in invalid],io='directory',array='empty string',downgrade='blocked')
class Borrow:
    def __init__(self,case):self.case=case;self.closed=False
    def __bool__(self):return False
    def close(self):self.closed=True
    def execute(self,*args):
        if self.case==0:raise s.MissingDecision('SAT','cannot decide')
        return dict(status='SAT',assignment=[3,3] if self.case==1 else [],translateNs=90000000000,
                    solveNs=90000000000,frames=[0,0],session='fresh')
for i,why in enumerate(['cannot decide','decision assignment','backend duration']):
    w=Borrow(i)
    r=s.solve(req,d/f'borrow{i}',cfg,worker=w)
    assert r['diagnostic']==why and w.closed and r['completedCalls']==0 and r['lastRoundCalls']==1
    assert r['status']==('BACKEND_ERROR' if i==0 else 'INVALID_MODEL')
client=s.Alloy(d/'none.log')
class Dead:
    stdin=io.StringIO()
    stdout=io.StringIO('UNSAT 1 0 17 19\n')
    def wait(self):return 5
client.worker=Dead()
try:client.execute(req,1e10)
except s.MissingDecision as ex:assert ex.status=='BACKEND_ERROR'
else:raise AssertionError('malformed frame')
assert client.worker is None
client.worker=Dead()
try:client.close()
except s.MissingDecision as ex:assert ex.status=='BACKEND_ERROR'
else:raise AssertionError('nonzero close')
for k in ('firstQuotient','reuse','stopRule'):
    try:s.validate(s.config(**{k:False}))
    except fe.Rejected:pass
    else:raise AssertionError(k)
# Trigger an allocation failure before START of the expected-text scan.
alloc0=s.allocate
counter=[0]
def allocate(*args):
    counter[0]+=1
    if counter[0]==2:raise MemoryError('before enumeration')
    return alloc0(*args)
with patch.object(s,'allocate',allocate):
    r=s.solve(req,d/'expect',s.config(engine='tiny',search='full',expected=True))
assert r['status']=='CAPACITY' and r['controlCalls']==0 and r['completedCalls']==1
p=fe.compile_bytes(b'{"schema":1,"trace":"unit","B":4}',b'1,1---0,0---prop---[2]------fact {root=x1}')
def expired():return 10
# The length barrier must run even before materialising the empty product.
with patch.object(dm,'product',side_effect=AssertionError('opened late product')),patch.object(dm.time,'monotonic',expired):
    try:dm.tiny(p,dm.allocate(p,4),'atlas-release',True,0,1)
    except TimeoutError:pass
    else:raise AssertionError('late')
log(8,invalid=['fabricated SAT','duplicate assignment','cost sum','exit 5','false options'],
    textBeforeStart=0,deadline='before product',borrowed='released')
