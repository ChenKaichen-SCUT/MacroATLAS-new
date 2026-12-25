"""Deterministic finite ambiguity family. Never reads a solver answer."""
from base import *
def family(t):
    task=t['task'];s=t['spec'];q=t['q'];xs=['x'+str(i) for i in range(len(t['aps']))]
    out={};stats=collections.defaultdict(collections.Counter)
    def add(tag,f,g=None):
        z=obj(g if g is not None else f)
        if z not in out:
            out[z]=dict(id=z,formula=f,tags=[])
            if g is not None:out[z]['nodes']=g
        if tag not in out[z]['tags']:out[z]['tags'].append(tag)
        else:stats[tag]['duplicate']+=1
        return z
    if 'mask' in s:
        def offer(tag,fragment):
            stats[tag]['generated']+=1
            f=subst(tup(s['mask']),{'?1':fragment})
            if len(ops(f))<=q:add(tag,f)
            else:stats[tag]['illegal']+=1
        for p in xs:
            offer('literal',p)
            for a in '!XFG':
                offer('unary',(a,p))
                for b in '!XFG':offer('double',(a,(b,p)))
            for y in xs:
                for a in ['&','|','->','U']:offer('binary',(a,p,y))
    else:
        old=t['old'];root=t['root']
        ports=[(x,j) for x in sorted(old) for j in range(len(old[x][1])) if (x,j)!=(root,0)]
        def edit(g,changes):
            a={k:[l,c.copy()] for k,(l,c) in g.items()}
            for (x,j),v in changes:a[x][1][j]=v
            return a
        def val(g,x):return g[x[0]][1][x[1]]
        def turn(g,ids):
            return edit(g,[((x,j),g[x][1][1-j]) for x in ids for j in [0,1]])
        staging=collections.defaultdict(dict)
        def offer(tag,g):
            stats[tag]['generated']+=1
            try:f,seen,_=graph_ast(root,g)
            except ValueError:stats[tag]['illegal']+=1;return
            if g[root][1][0]!=s['fixed'] or s['all_required'] and len(seen)!=len(old):
                stats[tag]['illegal']+=1;return
            if tag in ('directions','repeat_directions'):
                k=obj(g)
                if k in staging[tag]:stats[tag]['duplicate']+=1
                staging[tag][k]=(f,g)
            else:add(tag,f,g)
        offer('beta',old)
        for p in ports:
            for a in xs:
                if val(old,p)!=a:offer('reattach',edit(old,[(p,a)]))
        units=[v for v,(l,c) in old.items() if l=='U']
        combinations=[x for n in range(len(units)+1) for x in itertools.combinations(units,n)]
        for u in combinations:offer('directions',turn(old,u))
        for x,(l,c) in old.items():
            if l in ('U','->') and c[0]!=c[1]:offer('reverse',turn(old,[x]))
            if len(c)==2 and c[0]!=c[1]:
                for i in (0,1):
                    if (x,i) not in ports:continue
                    g=edit(old,[((x,i),c[1-i])]);offer('repeat',g)
                    for u in combinations:
                        if u:offer('repeat_directions',turn(g,u))
        for p,r in itertools.combinations(ports,2):
            if p[0]!=r[0] and val(old,p)!=val(old,r):offer('exchange',edit(old,[(p,val(old,r)),(r,val(old,p))]))
        for tag,staged in staging.items():
            stats[tag]['truncated']=max(0,len(staged)-256)
            for k in sorted(staged)[:256]:add(tag,*staged[k])
    H=[out[k] for k in sorted(out)];fam={}
    for tag in sorted(stats):
        ids=[i for i,h in enumerate(H) if tag in h['tags']]
        fam[tag]=sum(1<<i for i in ids)
        stats[tag]['valid']=len(ids);stats[tag]['order']=obj([H[i]['id'] for i in ids])
    return H,fam,stats
