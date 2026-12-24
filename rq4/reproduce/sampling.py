"""One shared pool per property. Projection and grouping are task-specific."""
from tasks import *
import random

def pool(k,r,plans):
    # m217 has returns to 0. No random strings outside the transition graph.
    def order(stage,x):return rank(k.name,r['id'],'shared',stage,x)
    rand=random.Random(int(order('source',17)[0],16))
    logs=[]
    for no,head,conn,loop in k.logs():
        if loop:logs.append(('log',no,head+conn+loop,len(head)+len(conn)))
    edges={a:sorted(k.out[a],key=lambda e:order('edge',e)) for a in k.access}
    assert all(a in k.close for a in k.access)
    def tour():
        p=[];a=k.start
        while not p or a!=k.start:
            e=rand.choice(edges[a]);p.append(e);a=k.edges[e][3]
            if len(p)>128:raise RuntimeError('return not guaranteed')
        return p
    model=[]
    for i in range(4000):
        prefix=sum((tour() for _ in range(rand.randrange(0,8))),[])
        cycle=sum((tour() for _ in range(rand.randrange(1,5))),[])
        model.append(('model',None,prefix+cycle,len(prefix)))
    guided=[]
    for cert in [r['pos'],r['neg']]+plans['repair'].get('criteria',[]):
        # Vary a legal prefix before an accepting witness, then check it again.
        path,j=cert['edges'],cert['loop']
        for i in range(180):
            prefix=sum((tour() for _ in range(rand.randrange(1,5))),[]) if i else []
            g=prefix+path;loop=len(prefix)+j
            ev=k.walk(g,loop)[1];a=tup(r['phi'])
            if cert in [r['pos'],r['neg']]:
                ok=val(a,ev,loop*2)==(cert==r['pos'])
            else:
                ok=(val(a,ev,loop*2)==val(plans['repair']['beta'],ev,loop*2))==(cert==plans['repair']['criteria'][1])
            if ok:guided.append(('product',None,g,loop))
    return logs+model+guided

def words(k,r,p,pool_,key):
    aps=p['aps'];phi=p['phi'];beta=p.get('beta')
    index={x:n for n,x in enumerate(aps)}
    stats=c.Counter();groups={}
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
                assert val(a,src,z['loop']*2)==val(a,ev,j)
            bits=[''.join('1' if i==x else '0' for i in range(len(aps))) for x in v]
            traces.append([z['positive'],j,bits]);ids.append(z['key'])
        if beta:assert {z['positive']==z['old'] for z in ys}=={True,False}
        packs.append(dict(seed=seed,h=h,traces=traces,ids=ids))
    for x in train+hidden:
        x['partition']='train' if x['key'] in taken else 'holdout'
        x.pop('v')
    return train+hidden,packs,stats
