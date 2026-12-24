"""One shared pool per property. Projection and grouping are task-specific."""
from tasks import *
import random

def pool(k,r,plans):
    def order(stage,x):return rank(k.name,r['id'],'shared',stage,x)
    rng=random.Random(int(order('source',17)[0],16))
    candidates=[]
    counts=c.Counter()
    def add(source,line,path,j):
        counts[source+'_draws']+=1
        if counts[source+'_draws']>10000:
            counts[source+'_excess']+=1
            return
        if not 0<=j<len(path)<=128:
            counts[source+'_length_or_dead']+=1
            return
        k.walk(path,j)
        candidates.append((source,line,path,j))
    for no,head,conn,loop in k.logs():
        add('log',no,head+conn+loop,len(head)+len(conn))
    def walk(limit,closures):
        a=k.start;path=[]
        for _ in range(rng.randrange(limit+1)):
            choices=sorted([e for e in k.out[a] if k.edges[e][3] in closures and
                 len(path)+1+len(closures[k.edges[e][3]])<=limit],key=lambda e:order('edge',e))
            if not choices:break
            e=rng.choice(choices);path.append(e);a=k.edges[e][3]
        return path,a
    lengths={q:head+cycle for q,(head,cycle) in k.close.items()}
    for i in range(4000):
        head,q=walk(128,lengths)
        conn,loop=k.close.get(q,([],[]))
        add('model',None,head+conn+loop,len(head)+len(conn))
    returns={a:k.bfs(a)[k.start] for a in k.access if k.start in k.bfs(a)}
    for cert in [r['pos'],r['neg']]+plans['repair'].get('criteria',[]):
        path,j=cert['edges'],cert['loop']
        k.walk(path,j)
        for i in range(180):
            head,q=walk(max(0,128-len(path)),returns) if i else ([],k.start)
            prefix=head+returns[q]
            add('product',None,prefix+path,len(prefix)+j)
    return candidates,counts

def words(k,r,p,pool_,key):
    aps=p['aps'];phi=p['phi'];beta=p.get('beta')
    index={x:n for n,x in enumerate(aps)}
    pool_,tally=pool_;stats=c.Counter(tally);groups={}
    for source,line,path,loop in pool_:
        stats[source+'_attempts']+=1
        if len(path)>128:
            stats[source+'_overlength']+=1;continue
        ev=k.walk(path,loop)[1];j=2*loop
        v=[index.get(x,-1) for x in ev]
        m,l=minimal(v,j)
        wk=hashof([aps,m[:l],m[l:]])
        # Each log line has exactly one completion. Repeated lines/paths coincide
        # on this same canonical word, so the word classes are the transitive closure.
        truth_=val(phi,ev,j)
        if wk in groups:
            z=groups[wk]
            assert equal(z['v'],z['loop']*2,v,j) and z['positive']==truth_
            if line:z['lines'].append(line)
            z['sources'].add(source)
            stats[source+'_duplicate']+=1;continue
        assert truth(phi,ev,j)==truth(p['orig'],ev,j)
        cyc=path[loop:]
        cyc,_=minimal(cyc,0)
        ring=min(tuple(cyc[i:]+cyc[:i]) for i in range(len(cyc)))
        z=dict(key=wk,positive=truth_,old=val(beta,ev,j) if beta else None,path=path,loop=loop,
               source=source,sources={source},lines=[line] if line else [],ring=hashof(ring),v=v)
        groups[wk]=z
        stats[source+'_unique']+=1
    for z in groups.values():z['sources']=sorted(z['sources'])
    stats['positive']=sum(z['positive'] for z in groups.values())
    stats['negative']=len(groups)-stats['positive']
    if min(stats['positive'],stats['negative'])<16:return [],[],stats
    sources=['log','model','product']
    def ranked(seq,stage):
        return sorted(seq,key=lambda x:key(stage,x['key']))
    def choices(seq,stage):
        stacks=[iter(ranked((z for z in seq if z['source']==s),stage)) for s in sources]
        return [z for col in itertools.zip_longest(*stacks) for z in col if z]
    # Include distinguish and preserve witnesses before choosing any training groups.
    train={};hidden=[]
    if beta:
        for same in (False,True):
            eligible=[z for z in groups.values() if (z['old']==z['positive'])==same]
            if not eligible:return [],[],stats
            z=choices(eligible,'required')[0];train[z['key']]=z
    for flag in (True,False):
        xs=[z for z in groups.values() if z['positive']==flag]
        count=min(96,max(16,len(xs)-min(len(xs)//2,100)))
        for z in choices(xs,'partition')[:count]:train[z['key']]=z
    train=list(train.values())
    rings={z['ring'] for z in train};taken={z['key'] for z in train}
    for flag in (True,False):
        xs=[z for z in groups.values() if z['positive']==flag and z['key'] not in taken]
        xs=ranked(xs,'holdout')
        xs.sort(key=lambda z:(z['ring'] in rings,beta is not None and z['old']==flag))
        hidden.extend(xs[:100])
    stats['shared_rings']=len(rings&{z['ring'] for z in hidden})
    assert not {n for z in train for n in z['lines']}&{n for z in hidden for n in z['lines']}
    assert not taken&{z['key'] for z in hidden}
    aut=spot.translate(infix(tup(r['orig'])),'TGBA')
    for z in train+hidden:
        ev=k.walk(z['path'],z['loop'])[1]
        assert word_check(aut,aps,ev,2*z['loop'])==z['positive']
    packs=[];seen=set()
    for seed in [17,41,83]:
        stage='sample-'+str(seed)
        mandatory=[]
        if beta:
            for same in (False,True):
                xs=[z for z in train if (z['old']==z['positive'])==same]
                mandatory.append(choices(xs,stage)[0])
        ys=[]
        for flag in (True,False):
            xs=[z for z in mandatory if z['positive']==flag]
            xs+=choices([z for z in train if z['positive']==flag and z not in mandatory],stage)
            assert len(xs)>=16
            ys+=xs[:16]
        ks=frozenset(z['key'] for z in ys)
        assert len(ks)==32
        if ks in seen:
            stats[str(seed)]='DUPLICATE_SAMPLE_SET';continue
        seen.add(ks)
        h=max(len(z['v']) for z in ys)
        traces=[];ids=[]
        for z in ys:
            v,j=align(z['v'],2*z['loop'],h);assert j%2==h%2==0
            ev=[aps[x] if x>=0 else None for x in v]
            assert val(phi,ev,j)==z['positive'] and word_check(aut,aps,ev,j)==z['positive']
            src=[aps[x] if x>=0 else None for x in z['v']]
            for a in [('X',aps[0]),('U',aps[0],aps[1]),phi]:
                aligned(a,src,z['loop']*2,ev,j)
            bits=[''.join('1' if i==x else '0' for i in range(len(aps))) for x in v]
            traces.append([z['positive'],j,bits]);ids.append(z['key'])
        if beta:assert {z['positive']==z['old'] for z in ys}=={True,False}
        packs.append(dict(seed=seed,h=h,traces=traces,ids=ids))
    for x in train+hidden:
        x['partition']='train' if x['key'] in taken else 'holdout'
        x.pop('v')
    return train+hidden,packs,stats

def aligned(a,x,j,y,k):
    assert equal(x,j,y,k)
    tx=truth(a,x,j);ty=truth(a,y,k)
    u=v=0;seen=set()
    while (u,v) not in seen:
        seen.add((u,v))
        assert (tx>>u)&1==(ty>>v)&1
        u=u+1 if u+1<len(x) else j
        v=v+1 if v+1<len(y) else k
    return len(seen)
