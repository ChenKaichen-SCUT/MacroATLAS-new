"""P01. Independent expectations for release and source certificates."""
import json, sys
from pathlib import Path
from audit5.source import read_bytes, Invalid, verify_graph
from audit5.certificate import verify
from release.frontend import compile_bytes
from release.search import solve, config

d=Path(sys.argv[1])
d.mkdir()
old='--old' in sys.argv
o=config(engine='tiny',search='full')
def trace(term):
    return f'1::0\n---\n0::0\n---\nF,G\n---\n[1]\n---\n\n---\nfact {{ {term} }}\n'.encode()
terms=['(some F) = not (some G)','(some F) = ! (some G)',
       '(some F) = (not (some G))','(some F) iff not (some G)']
for i,term in enumerate(terms):
    f=d/f'n{i}.trace'
    f.write_bytes(trace(term))
    j=f.with_suffix('.json')
    j.write_text(json.dumps(dict(schema=1,trace=f.name,B=2)))
    for req in (f,j):
        out=d/(req.name+'-proof')
        r=solve(req,out,o)
        assert r['status']=='OPTIMAL' and r['objective']==[1],r
        g=r['witness']
        assert g['nodes']==[['x0',[]],[g['nodes'][1][0],[0]]] and g['nodes'][1][0] in ('F','G')
        raw=(out/'request.json').read_bytes()
        a=compile_bytes(raw,f.read_bytes())
        error=cert=None
        try:
            p=read_bytes(raw,f.read_bytes())
            assert a==p
            v=verify_graph(p,2,g)
            assert v['structural'] and v['objective']==[1] and v['Eall']==1 and v['Vall']==2
        except Invalid as ex: error=str(ex)
        try:
            cert=verify(req,out,True,config=o,timeout_ms=120000)['proofLevel']
        except Invalid as ex: cert=str(ex)
        print(req.name,term,g,r['objective'],r['actualCalls'],error,cert)
        if old and i<2:
            assert ('not','!')[i] in error and 'reject' in cert
        else:
            assert error is None and cert=='source-enumerated'
    if not old:
        changed=json.loads(j.read_bytes())
        changed['objectives']=[{'kind':'min-size'}]
        j.write_text(json.dumps(changed))
        try: verify(j,out,True,config=o,timeout_ms=120000)
        except Invalid as ex: assert 'envelope' in str(ex)
        else: raise AssertionError('reused certificate')
        j.write_bytes(raw)
        assert verify(j,out,True,config=o,timeout_ms=120000)['status']=='OPTIMAL'
if not old:
    for term,truth in [('some F = not some G and some G',False),
                       ('some F = not (some G and some G)',True),
                       ('some F = !/*文*/!not some G some G',False),
                       ('all notin:F | some F != ! not notin !in G',False),
                       ('some F = not all v:G | v in F and some G',False)]:
        a=compile_bytes(raw,trace(term))
        p=read_bytes(raw,trace(term))
        g={'nodes':[['x0',[]],['F',[0]]],'root':0,'names':{}}
        actual=verify_graph(p,2,g)['structural']
        print(term,p['facts'],actual)
        assert a==p and actual is truth
