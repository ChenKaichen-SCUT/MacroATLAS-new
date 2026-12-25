"""Recompute raw decisions and joint denominators. Does not invoke any learner."""
from binding import *
from judge import judge,certificate
from domain import replay
from structure import audit
from oracle import frozen
from base import evaluate,graph_ast
from input_review import inspect
from report import outputs,details
from tableau import nonempty
def independently(meta,task,bundle):
    f=frozen(meta['formula']);ap=bundle['aps'];spec=task['spec']
    if 'graph' in meta:
        graph=meta['graph'];root=meta['root']
        assert len(graph)<=task['q']
        tree=graph_ast(root,graph)
        assert tree[0]==f
        reach=set()
        def visit(k):
            if k in reach or k in ap:return
            reach.add(k)
            for son in graph[k][1]:visit(son)
        visit(root)
        E={(x,y) for x,(_,cs) in graph.items() for y in cs}
        if 'names' in spec:
            assert all(graph[v][0]==op for v,op in spec['names'].items())
            assert root==spec['root'] and graph[root][1][0]==spec['fixed']
            assert not spec['all_required'] or set(spec['names'])<=reach
            saved={(p,c) for p,c in spec['pairs'] if p in reach and (p,c) in E}
            assert saved and meta['cost']==[len(saved),len(E)]
        else:assert meta['cost']==[len(E)]
    if 'mask' in spec:
        def match(p,x):
            if p=='?1':return
            if type(p)==str:assert p==x;return
            assert len(p)==len(x) and p[0]==x[0]
            for a,b in zip(p[1:],x[1:],strict=True):match(a,b)
        match(spec['mask'],f)
    for y,j,v in bundle['traces']:
        bits={a:sum(1<<i for i,u in enumerate(v) if u[k]=='1') for k,a in enumerate(ap)}
        assert y==evaluate(f,bits,len(v),j)&1
def totals():
    raw=table('review/outcomes.csv');pairs=table('review/pairs.csv')
    assert len(raw)==1126 and len(pairs)==644
    lookup={r['slot']:r for r in raw}
    for t,cnt in [('R-C',89),('R-R',151),('L-C',4),('L-R',4)]:
        for row in table('review/'+t+'.csv'):
            rows=[r for r in raw if r['track']==t and r['arm']=='D17' and r['tool']==row['tool']]
            assert cnt==len(rows)==int(row['N'])
            assert int(row['L'])==sum(x['delivery']=='LEGAL' for x in rows)
            for k,z in [('PASS','V'),('UNKNOWN','UNKNOWN'),('FAIL','FAIL'),('NA','undelivered')]:
                assert int(row[z])==sum(x['verdict']==k for x in rows)
    for r in pairs:
        m,a=[lookup[r[k]] for k in ('M_slot','other_slot')]
        assert m['task']==a['task'] and m['pack_sha']==a['pack_sha'] and m['tool']=='M' and a['tool']==r['other']
        assert (m['verdict']=='PASS')-(a['verdict']=='PASS')==int(r['delta'])
        assert sum(int(r[k]) for k in ['M_only','other_only','neither','both'])==1
    for z in table('review/matched.csv'):
        if z['variant']!='all':continue
        data=[r for r in pairs if (r['track'],r['arm'],r['other'])==(z['track'],z['arm'],z['tool']) and (z['sample']=='main' or r['subset']=='1')]
        assert len(data)==int(z['N'])
        for key in ['M_only','other_only','both','neither','joint','delta']:assert sum(int(x[key]) for x in data)==int(z[key])
def main():
    runtime=load('vm/stage-batch/root/build.json')
    assert sha('vm/stage-batch/root/build.json')==load('prereg/committed.json')['bundle']
    for key,h in runtime.items():
        if key.startswith(('M/','AO/','SO/','batch/','env/lib/')):assert sha(key)==h,key
    assert sha('experiment/guest.py')==runtime['root/guest.py']
    pre=load('blind/candidates.json');bindings=load('blind/mapping.json');post=load('blind/sealed.json')
    assert pre['binding']==sha('blind/mapping.json') and post['candidate_sha']==sha('blind/candidates.json')
    assert len(bindings)==len(set(bindings.values()))
    checked=set();verified=0;witnesses=0;late=0
    for (ref,z,d,receipt),r,rec in zip(collect(),lines('review/results.jsonl'),pre['record'],strict=True):
        k=r['slot'];assert k==ref['slot'] and r['elapsed_ns']==receipt['elapsed_ns'] and r['receipt_sha']==sha(d/'receipt.json')
        t,b=context(ref,z)
        if z['pack_sha'] not in checked:
            audit(t)
            sel=load('sampling/'+t['task']+'.json')
            test=inspect(t,ref['arm'],sel['packs'][ref['arm']],Path('public_inputs')/z['pack_sha'][:24],load(t['pool']),sel)
            assert test['pack_sha']==z['pack_sha'] and all(test[key]==s[key] for s in load('inventory/readback.json') if s['pack_sha']==z['pack_sha'] for key in test)
            checked.add(z['pack_sha'])
        candidate=Path('blind/candidates')/k
        index=Path('blind/evidence')/k
        assert sha(index)==r['evidence_sha'] and rec==[k,r['receipt_sha'],sha(candidate)]
        x=load(candidate)
        if x.get('cert_check'):
            y=certificate(d);old=x['cert_check']
            if old['status']=='CERT_UNKNOWN':late+=1
            else:assert old['status']==y['status'] and old['stdout']==y['stdout'] and old['exit']==y['exit']
        assert enc(judge(d,b,t,x.get('cert_check')))==enc(x)
        assert x['delivery']==r['delivery']
        code=bindings.get(k)
        ev=dict(slot=k,raw=r['receipt_sha'],delivery=sha(candidate),blind=code,queries=None,reply=None,data=z['data_proof_sha'])
        if r['delivery']=='LEGAL':
            independently(x,t,b)
            job=Path('blind/jobs')/code;ans=Path('blind/answers')/code
            assert sha(job)==pre['jobs'][code] and sha(ans)==post['answers'][code]
            assert enc(hide(t,b,z,x))==enc(load(job))
            result=load(ans);assert result['limit_s']==60 and result['verdict']==r['verdict']
            assert replay(load(job),result)
            for side,q in result['directions'].items():
                assert q['status']==r[side]
                witnesses+=q['status']=='WITNESS'
            ev.update(queries=sha(job),reply=sha(ans));verified+=1
        else:assert code is None and r['verdict']==r['false_accept']==r['false_reject']=='NA'
        assert load(index)==ev
    assert len(checked)==482 and verified==len(bindings)
    tables=outputs(details())
    for f,b in tables.items():assert (Path('review')/f).read_bytes()==b,f
    totals()
    print('OFFLINE REPLAY OK',len(checked),'unique packs, 1126 raw receipts,',verified,'legal,',witnesses,'verified witnesses,',late,'original certificate timeouts,',len(tables),'tables and report',flush=True)
if __name__=='__main__':main()
