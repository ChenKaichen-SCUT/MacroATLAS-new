"""Read-only recheck of public candidates. No learning, private archive, or solvers needed."""
from blind import explicit,product_case
from shared import *
from recheck_programs import relation,REVIEW
from delivery import inspect_graph

ROOT=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
def read(f):return load(ROOT/f)
def rows(f):
    with (ROOT/f).open(encoding='utf-8-sig',newline='') as st:return list(csv.DictReader(st))
def check():
    schedules={s['pack_id']:s for s in rows('protocol/schedule.csv')}
    metrics={(s['pack_id'],s['tool']):s for s in rows('reports/metrics.csv')}
    models={}
    for name in sorted({s['component_id'] for s in schedules.values()}):
        k=Model(name)
        root=REVIEW/'models'/name
        for lang in ['C','Java']:
            assert relation(k,load(root/'arithmetic'/lang/'relation.json'))==load(root/'second.json')[lang]
        props={x['id']:x for x in properties(k)}
        assert all(x['match'] for x in props.values())
        models[name]=(k,props)
    checks=c.Counter()
    for row in rows('reports/results.csv'):
        uid,a=row['pack_id'],row['tool']
        r=read(row['evidence_path'])
        if r['delivery'] not in ('VALID','OVER_BUDGET'):continue
        s=schedules[uid];m=metrics[uid,a]
        k,props=models[s['component_id']]
        assert k.name==s['component_id'] and s['grade']=='T'
        b=read('public_inputs/'+uid+'/bundle.json')
        path=Path('private')/k.name/s['property_id']/s['task_kind']
        p=read(path/'plan.json')
        assert tup(props[int(s['property_id'])]['phi'])==tup(p['phi'])
        ast=tup(r['formula'])
        if a!='S':
            f,features=inspect_graph(b,p,r['graph'],a,r['actual_scope'])
            assert ast==f and features['cost_vector']==r['cost_vector']
            if 'port_changes' in features:
                assert int(m['port_changes'])==features['port_changes']
                assert int(m['editable_kept'])==features['editable_kept']
            checks['graphs']+=1
        if 'mask' in b['structure']:assert matches(b['structure']['mask'],ast)
        assert allowed(ast,b['aps']) and (size(ast)<=15)==(r['delivery']=='VALID')
        for y,j,w in b['traces']:
            assert explicit(ast,word_events(w),j)==y
            checks['training_words']+=1
        psi=replace(ast,dict(zip(b['aps'],p['aps'])))
        hidden=[z for z in read(path/'words.json') if z['partition']=='holdout']
        good=c.Counter()
        for z in hidden:
            w=k.walk(z['path'],z['loop'])[1];j=2*z['loop']
            y=explicit(tup(p['phi']),w,j)
            assert y==z['positive']
            good[y]+=explicit(psi,w,j)==y
            checks['holdout_words']+=1
        assert [good[True],good[False]]==[int(m['true_positives']),int(m['true_negatives'])]
        v=read(m['check_log'])
        req=dict(aps=p['aps'],candidate=psi,ref=p['phi'],model=[k.n,k.start,k.edges])
        from blind import adjudicate
        again=adjudicate(req)
        rebuilt=again['products']
        if v['verdict']!='UNKNOWN':assert again['verdict']==v['verdict']
        else:checks['originally_unknown']+=1
        for direction,cert in v['products'].items():
            assert rebuilt[direction]['exists']==cert['exists']
            if cert['exists']:
                states,events=k.walk(cert['edges'],cert['loop'])
                assert states==cert['states'] and events==cert['events']
                j=cert['event_loop'];assert j==2*cert['loop']
                assert explicit(psi,events,j)==cert['candidate']!=cert['reference']==explicit(tup(p['phi']),events,j)
                checks['witnesses']+=1
            checks['directions']+=1
        checks['candidates']+=1
    print('Public model replay',dict(checks))
if __name__=='__main__':check()
