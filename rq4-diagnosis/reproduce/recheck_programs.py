"""Verify the locked native re-traversal and all recorded transitions including complements."""
from shared import *
DR=Path(__file__).resolve().parents[1]
REVIEW=DR/'diagnosis'

def relation(k,rel):
    assert rel[0][0]==k.start and not rel[0][2]
    assert len({(q,v) for q,v,_,_ in rel})==len(rel)
    visited={0};todo=[0];edges=set();rejects=0
    for i in todo:
        q,v,path,row=rel[i]
        assert len(row)==len(k.ins)
        for inp,(e,observed,nxt) in zip(k.ins,row,strict=True):
            expect=k.go.get((q,inp))
            assert e==expect
            if expect is None:
                assert observed=='REJECT' and nxt is None
                rejects+=1
            else:
                a,name,label,b=k.edges[e]
                assert name=='i'+inp and label=='o'+observed and rel[nxt][0]==b
                edges.add(e)
                if nxt not in visited:
                    visited.add(nxt);todo.append(nxt)
    assert visited==set(range(len(rel))) and edges==set(range(len(k.edges)))
    for i,(q,v,path,row) in enumerate(rel):
        j=0
        for e in path:
            j=next(t for f,_,t in rel[j][3] if f==e)
        assert i==j
    for line,head,conn,loop in k.logs():
        assert loop
        j=0
        for e in head+conn+loop:
            j=next(t for f,_,t in rel[j][3] if f==e)
    return dict(states=len(rel),rejects=rejects,checks=len(rel)*len(k.ins),edges=len(edges))

def grade(m):
    k=Model(m)
    root=REVIEW/'models'/m
    base=root/'arithmetic'
    meta=load(base/'metadata.json')
    assert meta['inputs']==k.ins and meta['outputs']==k.outs
    checks=load('audit/'+m+'/properties.json')
    if not all(x['match'] for x in checks) or not all(meta['mapping'].values()):return 'X'
    partial=False
    for lang in ('C','Java'):
        status=load(base/lang/'status.json')
        if status['divergences'] or status['paths'].get('original'):return 'X'
        if status['frontier'] or status['missing'] or status['paths'].get('bad_log'):partial=True
        if not (base/lang/'relation.json').is_file() or not (root/'second.json').is_file():partial=True
        if not partial:
            check=relation(k,load(base/lang/'relation.json'))
            assert check==load(root/'second.json')[lang]
            assert status['processed']==status['reached']==check['states']
            assert status['transitions']==check['checks']
            assert status['paths']['log']==sum(1 for _ in k.logs())
    return 'P' if partial else 'T'

def grades():
    for m in components():
        for v in ['arithmetic','data-structures']:
            d=Path('r')/v/m
            locked=load(REVIEW/'models'/m/v/'metadata.json')
            assert locked['hashes']=={p.name:fhash(p) for p in d.iterdir() if p.is_file()}
    g={m:grade(m) for m in components()}
    assert g==load(REVIEW/'choices.json')['models']
    return g
if __name__=='__main__':print(grades())
