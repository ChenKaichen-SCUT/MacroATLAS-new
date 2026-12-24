"""Build traceable inventory and eligibility tables from the pinned archive."""
from freeze import grade
from delivery import *
import gzip

from recheck_programs import grades, REVIEW
from sampling import aligned
def audit():
    gs=grades()
    inv=[];props=[];comp=[]
    for m,g in gs.items():
        k=Model(m)
        rows=load('audit/'+m+'/properties.json')
        base=OUT/'inventory'/m
        save(base/'properties.json',rows)
        logs=list(k.logs())
        save(base/'access.json',dict(components=k.components,access=k.access,closures=k.close,
             log_count=len(logs),extendible=sum(bool(z) for _,_,_,z in logs)))
        for v in ['arithmetic','data-structures']:
            q=Model(m,v)
            assert q.edges==k.edges and q.props==k.props and q.start==k.start
            assert q.file('*.csv').read_bytes()==k.file('*.csv').read_bytes()
            for f in sorted(q.d.iterdir()):
                if f.is_file():inv.append(dict(component_id=m,variant=v,name=f.name,sha256=fhash(f),C_mapping=q.mapping_ok))
            for r in rows:
                props.append(dict(component_id=m,variant=v,property_id=r['id'],primary_grade=g,
                     duplicate_variant=v!='arithmetic',legal=bool(k.close),rewrite=True,truth_match=r['match'],
                     official=r['official'],positive=r['pos']['exists'],negative=r['neg']['exists'],
                     semantic_group=r['language_group'],size=r['size'],within=r['size']<=15))
        comp.append(dict(component_id=m,grade=g,rows=2*len(rows),unique=len(rows),
            official_matches=sum(x['match'] for x in rows),
            certified_dual=sum(x['pos']['exists'] and x['neg']['exists'] for x in rows) if g=='T' else 0))
    for name,items in [('components',comp),('inventory',inv),('properties',props)]:
        table(OUT/'inventory'/(name+'.csv'),list(items[0]),items)

def audit_words():
    samples=[];source=[]
    schedules=list(csv.DictReader((OUT/'protocol/schedule.csv').open()))
    for m,i,kind in sorted(set((x['component_id'],x['property_id'],x['task_kind']) for x in schedules)):
        k=Model(m)
        path=OUT/'private'/m/i/kind;rel=path.relative_to(OUT)
        p=load(path/'plan.json');w=load(path/'words.json')
        ids={z['key']:z for z in w}
        assert len(w)==len(ids) and not set.intersection(*[{line for z in w if z['partition']==label for line in z['lines']} for label in ['train','holdout']])
        packed=c.defaultdict(list)
        unique_sets=set()
        amap=hashof(p['aps'])
        for s in schedules:
            if (s['component_id'],s['property_id'],s['task_kind'])!=(m,i,kind):continue
            b=getbundle(s);cert=load(path/(s['seed']+'.json'))
            assert hashof(b)==s['train_bundle_sha256'] and len(cert['ids'])==len(set(cert['ids']))==32
            assert sum(y for y,_,_ in b['traces'])==16
            assert frozenset(cert['ids']) not in unique_sets
            unique_sets.add(frozenset(cert['ids']))
            assert max(len(ids[x]['path'])*2 for x in cert['ids'])==cert['h']
            for wk,(y,j,trace) in zip(cert['ids'],b['traces'],strict=True):
                z=ids[wk];assert z['partition']=='train'
                raw=k.walk(z['path'],z['loop'])[1]
                x=[a if a in p['aps'] else None for a in raw]
                v=[p['aps'][int(a[1:])] if a else None for a in word_events(trace)]
                assert equal(x,z['loop']*2,v,j)
                for test in [('X',p['aps'][0]),('U',p['aps'][0],p['aps'][-1]),tup(p['phi'])]:
                    aligned(test,x,z['loop']*2,v,j)
                assert explicit(tup(p['phi']),v,j)==y==z['positive']
                packed[wk].append([s['pack_id'],s['seed'],j,len(v)])
            if kind=='repair':
                assert {ids[x]['positive']==ids[x]['old'] for x in cert['ids']}=={True,False}
        for z in w:
            wk=z['key']
            ev=k.walk(z['path'],z['loop'])[1]
            assert explicit(tup(p['phi']),ev,z['loop']*2)==z['positive']
            if kind=='repair':assert explicit(tup(p['beta']),ev,z['loop']*2)==z['old']
            for uid,seed,j,h in packed.get(wk,[('','','','')]):
                samples.append(dict(component_id=m,property_id=i,task_kind=kind,pack_id=uid,seed=seed,word_id=wk,source_kind=z['source'],
                                    log_id='|'.join(map(str,z['lines'])),edge_ids_path=str(rel/'words.json'),event_map_hash=amap,
                                    original_loop=z['loop']*2,word_key=wk,reference_truth=z['positive'],damaged_truth=z['old'],trace_group=wk,
                                    partition=z['partition'],alignment_loop=j,aligned_length=h,check_path=str(rel/'stats.json')))
        stats=load(path/'stats.json')
        source.append(dict(component_id=m,property_id=i,task_kind=kind,**stats))
    table(OUT/'inventory/words.csv',header('words')+['task_kind','pack_id','seed'],samples)
    table(OUT/'inventory/sources.csv',list(dict.fromkeys(k for row in source for k in row)),source)
    print('words, including per-pack uses',len(samples))

if __name__=='__main__':audit();audit_words()
