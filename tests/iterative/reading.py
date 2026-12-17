"""Hand-derived P01 boundary cases. No production traversal as reference."""
from pathlib import Path
import sys, json
from audit5.source import read_bytes, Invalid, Outside
from audit5.certificate import verify
from release.frontend import compile_bytes, Rejected
from release.search import config, solve
old='--old' in sys.argv
d=Path(sys.argv[1]); d.mkdir()
def envelope(**additional):
    return json.dumps(dict(dict(schema=1,B=2,trace='tx.trace'),**additional)).encode()
def trace(text):
    return b'1::0---0::0---F,G---[1]------'+text.encode()
def status(fn,*args):
    try: return 'OK',fn(*args)
    except (Rejected,Outside) as ex: return getattr(ex,'status','UNSUPPORTED'),None
    except (KeyError,TypeError,UnicodeError,json.JSONDecodeError):
        if not old: raise
        return 'INVALID_INPUT',None
    except Invalid: return 'INVALID_INPUT',None
    except OverflowError: return 'CAPACITY',None
V='INVALID_INPUT'
U='UNSUPPORTED'
O='OK'
mixed=[
 ('fact { foo[univ] }',{},V,(V,U)),
 ('fact { subNodes[x0,univ]=none }',{},V,(V,U)),
 ('fact { some univ }',{'objectives':[]},V,(U,V)),
 ('fact { all u:set F | true }',{'optional':{'U':'U'}},V,(U,V)),
 ('pred p[u:F] {true} fact {p[univ]}',{},U,(U,U)),
 ('fact { all u:set F | true }',{},U,(U,U)),
 ('fact { all root:root | some root }',{},O,(O,O))]
count=0
def check(raw,data,expect,before=None):
    global count
    count+=1
    a,b=(status(f,raw,data) for f in (compile_bytes,read_bytes))
    pair=a[0],b[0]
    if before: print(data,raw,pair)
    assert pair==(before if before and old else (expect,expect)),(pair,raw[:60],data[:120])
    if expect==O:
        assert a[1]==b[1]
        return a[1]
for text,metadata,exp,before in mixed:
    check(envelope(**metadata),trace(text),exp,before)
for raw in [b'{"trace":"tx.trace","B":2,"schema":1,"optional":{"A":"G","A":"G"}}',
            envelope(B=True),envelope(schema=True),envelope(trace='\ud800'),envelope()+b'{}',
            envelope(objectives=[{'kind':'retain-pairs','items':[[[],'x0']]}])]:
    check(raw,trace('fact {some F}'),V)
for body in ['true => some F else (true = none)','true => l else F','some F and',
             'all a,a:F | true','some F = not none', 'F !in !G','true != !in G','true !in false']:
    check(envelope(),trace('fact { '+body+' }'),V)
for decl in ['one sig and extends F {}','one sig x03 extends G {}','one sig A extends A {}',
             'fun f[]:DAGNode->DAGNode {none + F}','pred p[u:l] {true} fact {p[F]}']:
    check(envelope(),trace(decl),V)
for body in ['some F = ! /* aa */ ! (F not in G) some F','all v:F { v in F some G }',
             'true <=> 2 =< 3','true => false => true else true else true',
             'no (none <: none)','one root /* comment */ no (none :> F)']:
    check(envelope(),trace('fact { '+body+' }'),O)
code='/*🔎中*/\r\nfact {all root:root | all root:root | root=root}'
data=trace(code)
p=check(envelope(),data,O)
assert p['bindings']=={'10':3,'12':8,'14':8},p
i=data.index(b'fact');j=len(data[:i].decode())
assert p['spans'][0]==[i,i+4,j,j+4,j+1,j+5]
print('binding',p['bindings'],'span',p['spans'][0])
p=check(envelope(),trace('one sig A,B extends F {} {this.l=l}'),O)
assert p['bindings']=={'this/2/10':2,'this/4/10':4},p
p=check(envelope(),b'1;0,1::2[loop]---0---G---[1]------fact {some G}',O)
assert p['traces']==[[True,1,['1','0']],[False,0,['0']]]
check(envelope(),b'1;0,2::2[loop]---0---G---[1]------fact {some G}',V)
if not old:
    check(envelope(),trace('soft['+'1'*4097+'] fact {true}'),'CAPACITY')
    check(envelope().replace(b'"B": 2',b'"B": '+b'1'*4400),trace('fact {some G}'),'CAPACITY')
print('read pairs',count)
o=config(engine='tiny')
f=d/'tx.trace'
for k,term in enumerate(('fact { true = ! }','fact {some F} @','fact {foo[univ]}')):
    f.write_bytes(trace(term))
    out=d/f'reject{k}'
    r=solve(f,out,o)
    assert r['status']==V and not r['actualCalls']
    def result():
        try:return verify(f,out,config=o,timeout_ms=120000)['proofLevel']
        except Invalid as ex:return str(ex)
    good=result()
    print('rejection',k,good)
    assert good==('reject' if old and k==2 else 'source-rejection')
    if k==0:
        p=out/'request.json';payload=p.read_bytes();p.unlink()
        why=result()
        print('missing envelope',why)
        assert why==('source-rejection' if old else 'direct envelope presence')
        p.write_bytes(payload)
        assert result()=='source-rejection'
f=d/'missing.json'
f.write_bytes(envelope(trace="absent.trace"))
r=solve(f,d/'missing',o)
print('missing file',r['status'])
assert r['status']==(V if old else 'BACKEND_ERROR') and r['actualCalls']==0
