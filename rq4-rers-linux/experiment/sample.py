"""Construct all arms before any scored process is started."""
from rivals import *
from fractions import Fraction
from math import comb
import multiprocessing as mp
def look(v,names):
    values={a:0 for a in names}
    for i,row in enumerate(v):
        while row:
            b=row&-row;row-=b
            values[names[b.bit_length()-1]]|=1<<i
    return values
def full(w):
    a,b=w['word']
    return a+b,len(a)
def matrix(t,pool,H):
    xs={a:'x'+str(i) for i,a in enumerate(t['aps'])}
    alpha=[xs[v] for v in pool['alpha']]
    phi=subst(tup(t['phi']),xs)
    repair='beta' in t
    if repair:beta=subst(tup(t['beta']),xs)
    else:
        mask=tup(t['spec']['mask'])
        zero=subst(mask,{'?1':'Z'});one=subst(mask,{'?1':'O'})
    root=phi[1] if phi[0]=='G' else phi
    trigger=root[1] if root[0]=='->' else root[1][1] if root[0]=='|' and root[1][0]=='!' else None
    hs=[tup(r['formula']) for r in H]
    labels=[];union=0
    for w in pool['rows']:
        v,j=full(w);n=len(v);cache={};c=look(v,alpha)
        c['O']=(1<<n)-1
        def val(t):return evaluate(t,c,n,j,cache)
        y=val(phi)&1
        req=[];row=dict(y=y,obligations=req)
        if repair:
            z=val(beta)&1;row['z']=z
            req.append(str(y)+str(z))
            if t['track']=='Linux' and w['scenario'].startswith('edit') and y!=z:req.append('edit')
        else:
            observe=bool((val(zero)^val(one))&1)
            row['observable']=observe
            if observe:req.append('observable-'+str(y))
        if trigger is None:tr=not repair and observe
        else:tr=bool(val(trigger)&(((1<<n)-1) if phi[0]=='G' else 1))
        row['trigger']=tr if not repair or trigger else None
        if not repair and tr and y:req.append('trigger-positive')
        hits=0
        for k,f in enumerate(hs):
            if val(f)&1!=y:hits|=1<<k
        row['hits']=hex(hits);union|=hits
        labels.append(row)
    return labels,union
def sample(t):
    pool=read(t['pool']);rows=pool['rows'];task=t['task']
    hs,fam,stats=family(t);labels,union=matrix(t,pool,hs)
    required=[set(q['obligations']) for q in labels];allreq=set.union(*required)
    hits=[int(q['hits'],16) for q in labels]
    denominator={tag:(union&m).bit_count() for tag,m in fam.items()}
    for k in denominator:stats[k]['undistinguished']=fam[k].bit_count()-denominator[k]
    scale=math.lcm(*(v for v in denominator.values() if v))
    weights=[(m,scale//denominator[tag]) for tag,m in fam.items() if denominator[tag]]
    ids=list(range(len(rows)));word=[r['word'] for r in rows];rings=[tuple(v[1]) for v in word]
    y=[q['y'] for q in labels]
    cells=collections.Counter(str(r['y'])+str(r.get('z','')) for r in labels)
    rec=dict(task=task,H=hs,statistics=stats,families={k:hex(f) for k,f in fam.items()},killable=denominator,
      weight_scale=scale,labels=labels,available=sorted(allreq),packs={},cells=cells)
    if 'beta' in t:
        assert (cells['10'] or cells['01']) and (cells['00'] or cells['11'])
        if t['track']=='Linux':assert 'edit' in allreq
        p=sum(y);n=len(y)-p
        miss=Fraction(comb(cells['11'],16)*comb(cells['00'],16),comb(p,16)*comb(n,16))
        rec.update(p_miss=str(miss),p_miss_decimal=float(miss))
    def gain(i,left):return sum((hits[i]&left&m).bit_count()*k for m,k in weights)
    for arm in (['R17','D17','D41','D83'] if int(t['subset']) else ['D17','R17'] if task.startswith('DEV-') else ['D17']):
        chosen=[];loops=set();covered=0;todo=allreq.copy();steps=[];quota=[16,16]
        seed=int(arm[1:])
        if arm=='R17':
            order=sorted(ids,key=lambda i:(rank('random17',task,word[i]),encode(word[i])))
            random_ids=[i for b in [1,0] for i in [k for k in order if y[k]==b][:16]]
        else:tie=[rank('w',task,seed,key) for key in word]
        for k in range(32):
            if arm=='R17':i=random_ids[k]
            else:
                def priority(i):
                    return (-len(required[i]&todo),-gain(i,union&~covered),int(not todo and rings[i] in loops),tie[i])
                i=min((h for h in ids if quota[y[h]] and h not in chosen),key=priority)
            got=required[i]&todo;delta=gain(i,union&~covered)
            quota[y[i]]-=1
            chosen.append(i);covered|=hits[i];todo-=got
            steps.append(dict(index=i,obligations=sorted(got),gain=delta,new_loop=rings[i] not in loops,
                       left={a:(m&union&~covered).bit_count() for a,m in fam.items()}))
            loops.add(rings[i])
        assert quota==[0,0] and len(set(chosen))==32 and (not todo or arm=='R17')
        cov={k:(covered&m).bit_count()/denominator[k] if denominator[k] else None for k,m in fam.items()}
        mean=sum(f for f in cov.values() if f is not None)/len(weights) if weights else None
        residual={tag:(m&~covered).bit_count() for tag,m in fam.items()}
        review={}
        if arm!='R17':
            for tag,m in fam.items():
                alive=[i for i,h in enumerate(hs) if (m&~covered)>>i&1]
                review[tag]=sorted(alive,key=lambda i:(rank('residual',task,arm,hs[i]['id']),hs[i]['id']))[:2]
        err=[i for i in chosen if 'beta' in t and labels[i]['z']!=y[i]]
        def lengths(bag):return [len(full(rows[i])[0]) for i in bag]
        active=0
        for i in chosen:
            for v in full(rows[i])[0]:active|=v
        rec['packs'][arm]=dict(ids=chosen,steps=steps,coverage=cov,mean=mean,
            union_rate=covered.bit_count()/union.bit_count() if union else None,killed=covered.bit_count(),
            residual=residual,probes=review,missed=sorted(todo),loops=len(loops),
            trigger_positive=sum(bool(labels[i]['trigger']) and y[i] for i in chosen),inactive=[a for i,a in enumerate(pool['alpha']) if not active>>i&1],
            old_errors=len(err) if 'beta' in t else None,old_false_accept=sum(not y[i] for i in err) if 'beta' in t else None,
            old_false_reject=sum(y[i] for i in err) if 'beta' in t else None,discriminating_lengths=lengths(err),
            lengths=lengths(chosen),original_lengths=[rows[i]['original'] for i in chosen])
    rec['overlap']={}
    for l,r in itertools.combinations(rec['packs'],2):
        a,b=(set(rec['packs'][x]['ids']) for x in (l,r))
        rec['overlap'][l+'-'+r]=[len(a&b),len(a|b)]
    save('sampling/'+task+'.json',rec)
    return (task,len(hs),len(rows),len(rec['packs']))
def worker(file):return sample(read(file))
if __name__=='__main__':
    tasks=sorted(Path('source/development').glob('*.json'))+sorted(Path('tasks').glob('*.json'))
    with mp.get_context('fork').Pool(7) as p:
        for i,info in enumerate(p.imap_unordered(worker,tasks),1):
            print(i,*info,flush=True)
