"""Generation utilities. ASTs have a string leaf and operator tuples."""
import json,hashlib,csv,sys,re,itertools,collections,math,random
from pathlib import Path
def encode(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def H(b):return hashlib.sha256(b).hexdigest()
def obj(x):return H(encode(x))
def rank(*args):return obj(['rq4-rers-linux-v1',*args])
def read(path):return json.loads(Path(path).read_bytes())
def save(path,x):
    f=Path(path);f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(encode(x)+b'\n')
def table(f):return list(csv.DictReader(open(f,newline='')))
def writecsv(f,rs):
    with Path(f).open('w',newline='') as h:
        w=csv.DictWriter(h,rs[0],lineterminator='\n');w.writeheader();w.writerows(rs)
def tup(x):return tuple(map(tup,x)) if type(x) in (tuple,list) else x
def parts(x):
    yield x
    if type(x)!=str:
        for a in x[1:]:yield from parts(a)
def atoms(x):return set(z for z in parts(x) if isinstance(z,str) and z!='?1')
def ops(x):return list(dict.fromkeys(z for z in parts(x) if not isinstance(z,str)))
def subst(x,d):return d.get(x,x) if type(x)==str else (x[0],*(subst(a,d) for a in x[1:]))
def abstract(x,n):return n.get(x,x) if type(x)==str else n[x]
def as_graph(x,n):return {n[a]:[a[0],[abstract(z,n) for z in a[1:]]] for a in ops(x)}
def show(x):return x if type(x)==str else x[0]+'('+','.join(map(show,x[1:]))+')'
def graph_ast(r,g):
    known={};stack=set()
    def go(v):
        if v not in g:return v
        if v in known:return known[v]
        if v in stack:raise ValueError('cycle')
        stack.add(v);a,ch=g[v]
        known[v]=(a,*map(go,ch));stack.remove(v)
        return known[v]
    root=go(r);active=set(known)
    for v in g:go(v)
    return root,active,known
def cut(f,p=''):
    if not p:return '?1'
    k=1+(p[0]=='R')
    return (*f[:k],cut(f[k],p[1:]),*f[k+1:])
LABEL={'!':'Neg','U':'Until','&':'And','|':'Or','->':'Imply','X':'X','F':'F','G':'G'}
def build(row,phi,alpha,mask=None,old=None,back=None):
    t=row['task'];rers=row['track']=='RERS'
    aps=sorted(alpha,key=lambda a:(rank('ap',row['track'],row['unit'],row['property'],a),a))
    ren={s:'x'+str(i) for i,s in enumerate(aps)}
    base=dict(row,aps=aps,q=15 if rers else 16,phi=phi)
    if mask is not None:
        def location(x):
            if x=='?1':return ''
            for d,z in zip('LR',x[1:]):
                if '?1' in parts(z):return d+location(z)
            raise ValueError('missing hole')
        names={a:'t'+str(i) for i,a in enumerate(ops(phi))}
        target=as_graph(phi,ren|names)
        return base|dict(root=names[phi],target=target,spec=dict(mask=subst(mask,ren)),hole=location(mask))
    named={};count=collections.Counter()
    for i,a in sorted(enumerate(ops(old)),key=lambda e:(rank('node',t,e[0]),e[0])):
        k=a[0];named[a]=LABEL[k]+str(count[k]);count[k]+=1
    names=ren|named
    damaged=as_graph(old,names)
    if back:
        new={v:names[w] for v,w in back.items()}
    else:
        available=collections.defaultdict(list);new={}
        for v in ops(old):available[v[0]].append(named[v])
        for v in ops(phi):
            if available[v[0]]:new[v]=available[v[0]].pop(0)
            else:new[v]='add'+str(len(new))
    target=as_graph(phi,ren|new)
    for a in set(damaged)-set(target):
        lbl,cs=damaged[a]
        target[a]=[lbl,['x0']*len(cs)]
    root=named[old]
    assert new[phi]==root and target[root][1][0]==damaged[root][1][0]
    spec=dict(root=root,fixed=damaged[root][1][0],all_required=rers,names={i:a for i,(a,_) in damaged.items()},
              pairs=sorted({(i,c) for i,(_,cs) in damaged.items() for c in cs}))
    return base|dict(root=root,spec=spec,beta=old,target=target,old=damaged)
def short(w,j):
    n=len(w)
    assert 0<=j<n
    for p in range(1,n-j+1):
        if (n-j)%p==0 and w[j:j+p]*((n-j)//p)==w[j:]:break
    while j and w[j-1]==w[j+p-1]:j-=1
    return tuple(w[:j]),tuple(w[j:j+p])
def evaluate(tree,lookup,n,j,memo=None):
    cache={} if memo is None else memo
    mask=(1<<n)-1
    def nx(x):return x>>1|(x>>j&1)<<(n-1)
    def until(a,b):
        y=b
        while True:
            z=b|a&nx(y)
            if z==y:return y
            y=z
    def do(x):
        if type(x)==str:return lookup.get(x,0)
        if x in cache:return cache[x]
        o=x[0];a=do(x[1])
        if o=='!':z=mask^a
        elif o=='X':z=nx(a)
        elif o=='F':z=until(mask,a)
        elif o=='G':z=mask^until(mask,mask^a)
        else:
            b=do(x[2])
            if o=='U':z=until(a,b)
            elif o=='|':z=a|b
            elif o=='&':z=a&b
            elif o=='->':z=(mask^a)|b
            else:raise ValueError(o)
        cache[x]=z;return z
    return do(tree)
