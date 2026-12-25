"""Second selection reader: no generator imports. Use integer bit sets to retest gains."""
from oracle import *
from rers_check import ranked,canon
from structure import graph,cost,holes,audit
import math,sys
def read(f):return json.loads(Path(f).read_bytes())
def flatten(w):return w[0]+w[1],len(w[0])
def verify(t,deep=True):
    task=t['task'];spec=t['spec'];aps=t['aps'];phi=frozen(t['phi'])
    xs=['x'+str(i) for i in range(len(aps))]
    data=read('sampling/'+task+'.json');pool=read(t['pool'])
    competitors=data['H'];masks={k:int(v,16) for k,v in data['families'].items()}
    assert len(competitors)==len({x['id'] for x in competitors})
    for i,h in enumerate(competitors):
        if 'nodes' in h:
            f,d=graph(t['root'],h['nodes'],spec,xs,t['q'])
        else:
            f=frozen(h['formula']);holes(frozen(spec['mask']),f)
            assert leaves(f)<=set(xs) and cost(f)<=t['q']
        assert frozen(h['formula'])==f
        assert set(h['tags'])=={k for k,mask in masks.items() if mask>>i&1}
    labels=data['labels']
    assert len(labels)==len(pool['rows'])
    hits=[int(q['hits'],16) for q in labels];full=0
    for q in hits:full|=q
    sizes={k:(v&full).bit_count() for k,v in masks.items()}
    assert sizes==data['killable']
    flags=[set(v['obligations']) for v in labels]
    allflags=set().union(*flags)
    fam={k:v for k,v in masks.items() if sizes[k]}
    scale=math.lcm(*(sizes[k] for k in fam))
    weights=[(m,scale//sizes[k]) for k,m in fam.items()]
    keys=[frozen(w['word']) for w in pool['rows']]
    assert len(set(keys))==len(keys)
    def points(i):return sum((hits[i]&left&mask).bit_count()*w for mask,w in weights)
    def y(i):return labels[i]['y']
    assert min(sum(y(i)==a for i in range(len(keys))) for a in (0,1))>=16
    selected=set()
    for arm,rec in data['packs'].items():
        chosen=rec['ids'];selected.update(chosen)
        assert len(set(chosen))==len(chosen)==32 and sum(y(i) for i in chosen)==16
        if arm=='R17':
            wanted=set()
            for a in [0,1]:wanted.update(sorted([i for i in range(len(keys)) if y(i)==a],key=lambda v:(ranked('random17',task,keys[v]),keys[v]))[:16])
            assert set(chosen)==wanted
        else:
            order=sorted(range(len(keys)),key=lambda i:(ranked('w',task,int(arm[1:]),keys[i]),keys[i]))
            need=allflags.copy();rem=[16,16];left=full;rings=set()
            for k,pick in enumerate(chosen):
                can=[i for i in order if rem[y(i)]]
                best=max(can,key=lambda i:(len(need&flags[i]),points(i),not need and keys[i][1] not in rings))
                assert best==pick,(task,arm,k,pick,best)
                assert rec['steps'][k]['gain']==points(best)
                need-=flags[pick];rem[y(pick)]-=1;left&=~hits[pick]
                rings.add(keys[pick][1]);order.remove(pick)
                assert rec['steps'][k]['left']=={n:(left&m).bit_count() for n,m in masks.items()}
            assert not need
        u=0
        for i in chosen:u|=hits[i]
        assert u.bit_count()==rec['killed']
        for fam_name,mask in masks.items():
            assert rec['residual'][fam_name]==(mask&~u).bit_count()
    if deep:
        aut=spot.translate(infix(phi))
        if 'beta' in t:beta=frozen(t['beta']);oldaut=spot.translate(infix(beta))
        for i in selected:
            w,j=flatten(keys[i])
            v=[{a for k,a in enumerate(pool['alpha']) if row>>k&1} for row in w]
            assert y(i)==eval_at(phi,v,j)==word_test(aut,aps,v,j)
            if 'beta' in t:assert labels[i]['z']==eval_at(beta,v,j)==word_test(oldaut,aps,v,j)
    return dict(task=task,verified=len(selected),competitors=len(competitors),pool=len(keys),checked_steps=sum(32 for arm in data['packs'] if arm!='R17'))
def worker(p):return verify(read(p))
if __name__=='__main__':
    import multiprocessing as mp
    with mp.get_context('fork').Pool(6) as pool:
        rs=list(pool.imap(worker,sorted(Path('tasks').glob('*.json'))+sorted(Path('source/development').glob('*.json'))))
    Path('inventory/sample-audit.json').write_text(json.dumps(rs,indent=2)+'\n')
    print('Sample audits',len(rs),sum(x['verified'] for x in rs),sum(x['checked_steps'] for x in rs))
