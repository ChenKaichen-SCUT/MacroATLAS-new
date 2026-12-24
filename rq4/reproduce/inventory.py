"""Build traceable inventory and eligibility tables from the pinned archive."""
from freeze import grade
from delivery import *
import gzip

def components(k):
    rev=c.defaultdict(list)
    for a,_,_,b in k.edges:rev[b].append(a)
    seen=set();post=[]
    def postvisit(q):
        if q in seen:return
        seen.add(q)
        for u in k.out[q]:postvisit(k.edges[u][3])
        post.append(q)
    sys.setrecursionlimit(10000);postvisit(k.start)
    groups=[]
    def add(q,group):
        if q in seen:
            seen.remove(q);group.append(q)
            for x in rev[q]:add(x,group)
    for q in reversed(post):
        if q in seen:
            group=[];add(q,group);groups.append(sorted(group))
    assert sum(map(len,groups))==len(k.access)
    return dict(sccs=groups,cyclic=sum(any(k.loops[x] for x in group) for group in groups),live_states=len(k.close))

def audit():
    inv=[];props=[];totals=[]
    for m in ('m217','m34','m85'):
        src=Path('audit')/m;dst=OUT/'inventory'/m
        k=Model(m);g=grade(m)
        info=load(src/'coverage.json')
        assert info['symbols'][0]==info['symbols'][1]
        # The partial failing pair is not included in "processed" or tested_inputs.
        if info['mismatch']:
            info['failed_pair_tests']=k.inputs.index(info['mismatch']['prefix'][-1])+1
        scope=components(k)
        rows=load(src/'properties.json')
        save(dst/'properties.json',rows)
        save(dst/'source_replay.json',load(src/'crosscheck.json'))
        model_cert=dst/'coverage.json'
        data=dict(grade=g,reference=dict(initial=k.start,declared_edges=k.de,declared_states=k.n,**scope),
                  c_relation=info,official_matches=sum(r['match'] for r in rows),
                  coverage_relation_sha256=sha(gzip.decompress((src/'relation.jsonl.gz').read_bytes())),
                  replay_sha256=sha(gzip.decompress((src/'logs.jsonl.gz').read_bytes())),
                  differences_sha256=fhash(src/'differences.json'))
        if g=='T':
            relation=[json.loads(x) for x in gzip.open(src/'relation.jsonl.gz','rt')]
            assert len(relation)==info['pairs'] and len({(q,tuple(v)) for q,v,_ in relation})==len(relation)
            for q,v,edges in relation:
                assert sorted(e for e,_ in edges)==sorted(k.out[q])
                assert all(relation[t][0]==k.edges[e][3] for e,t in edges)
            save(dst/'relation.json',relation)
        save(model_cert,data)
        raw=c.Counter();counts=c.Counter()
        for no,head,conn,cy in k.logs():
            raw[len(head)*2]+=1
            counts['logs']+=1
            counts['extensible']+=bool(cy)
            counts['sample_length_ok']+=bool(cy) and 2*(len(head)+len(conn)+len(cy))<=256
            counts['original_events']+=2*len(head)
            counts['added_events']+=2*(len(conn)+len(cy))
        counts['raw_length_distribution']=raw
        save(dst/'log_summary.json',counts)
        distinct=set();inc=0
        for variant in ['arithmetic','data-structures']:
            other=Model(m,variant)
            maph=fhash(other.file('*mapping*'))
            for f in sorted(other.d.iterdir()):
                if not f.is_file():continue
                inv.append(dict(component_id=m,variant_id=variant,artifact_path=str(Path('rers_19_industrial_ltl_training')/variant/m/f.name),sha256=fhash(f),
                                kind=f.suffix[1:] if f.suffix!='.txt' else 'alphabet' if 'mapping' in f.name else 'properties',
                                alphabet_map_hash=maph,declared_states=k.n,reachable_states=len(k.access),
                                declared_edges=k.de,listed_edges=len(k.edges),coverage_proof=str(model_cert.relative_to(OUT)),
                                remaining_frontier=info['remaining_frontier'],grade=g,
                                reason=('CLOSED_ARITHMETIC_C' if g=='T' else 'SOURCE_CONFLICT')+(' / C_MAP_MISMATCH' if not other.mapping_ok else '')))
            for x in rows:
                h=hashof(x['phi']);duplicate=h in distinct;distinct.add(h)
                dual=x['pos']['exists'] and x['neg']['exists']
                if not duplicate and dual and g=='T':inc+=1
                status=('CLONE' if duplicate else 'MODEL_'+g if g!='T' else 'VERDICT_MISMATCH' if not x['match'] else
                        'CONSTANT_TRUE' if not x['neg']['exists'] else 'CONSTANT_FALSE' if not x['pos']['exists'] else
                        'REF_OUT_OF_SCOPE' if x['size']>15 else 'ELIGIBLE')
                props.append(dict(component_id=m,property_id=x['id'],variant=variant,source_path=str(other.file('*properties.txt').relative_to('r')),
                                  original_number=x['id'],formula_hash=h,private_ast_path=str((dst/'properties.json').relative_to(OUT)),
                                  official_verdict=x['official'],model_verdict=not x['neg']['exists'],positive_exists=x['pos']['exists'],
                                  negative_exists=x['neg']['exists'],rewrite_result='SPOT_EQUIVALENT',clone_group=m+'-'+h[:16],grade=g,
                                  eligibility=status,reason='' if status=='ELIGIBLE' else status,line=x['line'],dag_size=x['size'],language_group=m+'-'+str(x['language_group'])))
        totals.append(dict(component_id=m,grade=g,rows=2*len(rows),unique=len(distinct),official_matches=data['official_matches'],
                           constant_true=sum(not x['neg']['exists'] for x in rows),constant_false=sum(not x['pos']['exists'] for x in rows),
                           dual=sum(x['pos']['exists'] and x['neg']['exists'] for x in rows),certified_dual=inc,
                           logs=counts['logs'],extended=counts['extensible'],within_limit=counts['sample_length_ok']))
    table(OUT/'inventory/inventory.csv',header('inventory'),inv)
    table(OUT/'inventory/properties.csv',header('properties')+['variant','line','dag_size','language_group'],props)
    table(OUT/'inventory/components.csv',list(totals[0]),totals)
    print(len(inv),len(props),totals)

def audit_words():
    samples=[];source=[]
    schedules=list(csv.DictReader((OUT/'protocol/schedule.csv').open()))
    for m,i,kind in sorted(set((x['component_id'],x['property_id'],x['task_kind']) for x in schedules)):
        k=Model(m)
        path=OUT/'private'/m/i/kind;rel=path.relative_to(OUT)
        p=load(path/'plan.json');w=load(path/'words.json')
        ids={z['key']:z for z in w}
        packed=c.defaultdict(list)
        amap=hashof(p['aps'])
        for s in schedules:
            if (s['component_id'],s['property_id'],s['task_kind'])!=(m,i,kind):continue
            b=getbundle(s);cert=load(path/(s['seed']+'.json'))
            assert hashof(b)==s['train_bundle_sha256'] and len(cert['ids'])==len(set(cert['ids']))==32
            assert sum(y for y,_,_ in b['traces'])==16
            assert max(len(ids[x]['path'])*2 for x in cert['ids'])==cert['h']
            for wk,(y,j,trace) in zip(cert['ids'],b['traces'],strict=True):
                z=ids[wk];assert z['partition']=='train'
                raw=k.walk(z['path'],z['loop'])[1]
                x=[a if a in p['aps'] else None for a in raw]
                v=[p['aps'][int(a[1:])] if a else None for a in word_events(trace)]
                assert equal(x,z['loop']*2,v,j)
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
