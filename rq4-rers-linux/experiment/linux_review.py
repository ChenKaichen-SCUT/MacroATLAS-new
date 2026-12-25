"""Independent Linux review. Parse original git bytes via reduction, do not consume generated ASTs."""
from oracle import *
from structure import cost,audit
def read(f):return json.loads(Path(f).read_bytes())
def read_ltl(p):
    expr={}
    for line in p.read_text().splitlines():
        if '=' in line:
            key,v=line.split('=');key=key.strip()
            assert key not in expr
            expr[key]=v
        elif line.strip():expr[key]+=line
    def tree(s):
        tokens=re.findall(r'[A-Z][A-Z0-9_]*|\w+|[()]',s)
        assert ''.join(tokens)==''.join(s.split())
        groups=[[]]
        for t in tokens+[')']:
            if t=='(':groups.append([]);continue
            if t!=')':groups[-1].append(t);continue
            z=groups.pop();op=None;neg=[];node=None;binary=None
            for a in z:
                if a in ('not','always'):neg.append('!' if a=='not' else 'G')
                elif a in ('and','or','until','imply'):
                    assert binary in (a,None);binary=op=a
                else:
                    assert isinstance(a,tuple) or a.isupper()
                    while neg:a=neg.pop(),a
                    if node is None:node=a
                    else:node=({'and':'&','or':'|','until':'U','imply':'->'}[op],node,a);op=None
            assert not neg and node is not None and op is None
            if groups:groups[-1].append(node)
        assert not groups
        return node
    return {x:tree(y) for x,y in expr.items()}
def expand(f,defs,stop=(),path=()):
    if type(f)==str:
        assert f not in path
        if f in defs and f not in stop:return expand(defs[f],defs,stop,path+(f,))
        return f
    return (f[0],*(expand(z,defs,stop,path) for z in f[1:]))
def linux(case):
    r,=[x for x in read('kit/anchors/linux.json') if x['case']==case]
    defs=[]
    for k in ('parent','commit'):
        f=Path('upstream/linux')/r[k]/'sleep.ltl'
        assert hashlib.sha256(f.read_bytes()).hexdigest()==r[k+'_sha256']
        assert f.read_bytes()==(Path('upstream/snapshots')/(r[k]+'.ltl')).read_bytes()
        defs.append(read_ltl(f))
    d,e=defs
    shared={}
    for name in d.keys()&e.keys()-{'RULE'}:
        a=expand(name,d)
        if a==expand(name,e) and all(type(g)==str or g[0] in ('!','|','&','->') for _,g in locations(a)):
            shared[name]=a
    b,p=[expand('RULE',defs,shared) for defs in (d,e)]
    used=leaves(b)|leaves(p)
    shared={k:v for k,v in shared.items() if k in used}
    beta,phi=[expand('RULE',defs) for defs in (d,e)]
    assert [replace(t,shared) for t in [b,p]]==[beta,phi]
    assert sorted(used)==r['public_alphabet_before_anonymization'] and sorted(shared)==r['shared_predicates']
    assert [cost(k) for k in (b,p,beta,phi)]==[r[k] for k in ('old_ops','new_ops','old_raw_ops','new_raw_ops')]
    return dict(abstract_old=b,abstract_new=p,beta=beta,phi=phi,signals=shared,raw=sorted(leaves(beta)|leaves(phi)),public=sorted(used))
def cell_check(case):
    data=linux(case)
    old,new=data['beta'],data['phi']
    p=Product(None,data['raw'])
    rec={}
    for i,j in itertools.product((0,1),repeat=2):
        f=('&',new if i else ('!',new),old if j else ('!',old))
        q=p.decide(f)
        if q['status']=='WITNESS':
            v,t=witness(q)
            assert (eval_at(new,v,t),eval_at(old,v,t))==(bool(i),bool(j))
        rec[str(i)+str(j)]=q
    if case=='L3':
        a,b,c=['NANOSLEEP_CLOCK_'+x for x in ['MONOTONIC','TAI','REALTIME']]
        one=('G',('&',('|',a,('|',b,c)),('!',('|',('&',a,b),('&',c,('|',a,b))))))
        narrow=p.decide(('&',one,('!',('&',('->',old,new),('->',new,old)))))
        assert narrow['status']=='EMPTY' and rec['10']['status']=='WITNESS'
        data['narrow']=narrow
    data['cells']=rec
    assert any(rec[k]['status']=='WITNESS' for k in ('10','01'))
    print(case,{k:v['status'] for k,v in rec.items()},flush=True)
    Path('source/checked/'+case+'.json').write_text(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n')
def validate(case):
    x=linux(case)
    data=read('source/checked/'+case+'.json')
    candidates=read('private/'+case+'.json')
    scenarios=read('private/'+case+'-events.json')
    cell=collections.Counter();seen=set();tests=[]
    for t in ['C','HIST']:
        task=read('tasks/Linux-'+case+'-sleep-'+t+'.json')
        assert frozen(task['phi'])==x['abstract_new']
        if t=='HIST':assert frozen(task['beta'])==x['abstract_old']
        details=audit(task)
        if t=='HIST':assert details['objects']==next(z for z in read('kit/anchors/linux.json') if z['case']==case)['typed_union']
        tests.append(details)
    for item in scenarios:
        vs=[set(a) for a in item['raw']];j=item['j']
        assert all(v<=set(x['raw']) for v in vs)
        ab=[row|{s for s,v in x['signals'].items() if eval_at(v,vs,j,t)} for t,row in enumerate(vs)]
        y,z=[eval_at(x[k],vs,j) for k in ['phi','beta']]
        assert (y,z)==(eval_at(x['abstract_new'],ab,j),eval_at(x['abstract_old'],ab,j))
        assert (y,z)==(item['y'],item['z'])
        assert [sum(1<<i for i,k in enumerate(x['public']) if k in v) for v in ab]==item['bits']
    from rers_check import canon
    for w in candidates['rows']:
        item=scenarios[w['attempt']]
        key=frozen(canon(item['bits'],item['j']))
        assert frozen(w['word'])==key and key not in seen;seen.add(key)
        cell[str(item['y'])+str(item['z'])]+=1
    assert set(cell)=={k for k,c in data['cells'].items() if c['status']=='WITNESS'}
    assert min(cell['00']+cell['01'],cell['11']+cell['10'])>=16
    print(case,cell,len(scenarios),len(seen))
    return dict(cells=cell,attempts=len(scenarios),distinct=len(seen),graphs=tests)
if __name__=='__main__':
    import sys
    cases=[x['case'] for x in read('kit/anchors/linux.json')]
    if sys.argv[-1]=='generate_cells':
        for k in cases:cell_check(k)
    else:
        Path('inventory/linux-embedding.json').write_text(json.dumps({k:validate(k) for k in cases},indent=2)+'\n')
