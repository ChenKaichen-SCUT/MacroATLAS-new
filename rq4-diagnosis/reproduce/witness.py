"""Reconstruct independent witnesses from the frozen references, outside all learning VMs."""
from delivery import *
from tasks import named
sys.path.insert(0,str(Path('M/scripts').resolve()))
from audit5.source import read_bytes,verify_graph
from audit5.certificate import direct_bytes

def canonical(graph,aps):
    root,nodes,names=graph
    ids={a:k for k,(a,ls) in nodes.items() if not ls}
    order=[ids[a] for a in aps]+[k for k,(_,ls) in nodes.items() if ls]
    assert set(order)==set(nodes)
    m={k:i for i,k in enumerate(order)}
    return dict(root=m[root],nodes=[[nodes[k][0],[m[i] for i in nodes[k][1]]] for k in order],
                names={a:m[x] for a,x in names.items()})
def source(s):
    f=OUT/'public_inputs'/s['pack_id']/'input.trace'
    data=f.read_bytes()
    return read_bytes(direct_bytes(f,data),data)
def verify(s,graph,scope=None):
    p=source(s)
    final=p['B']
    x=verify_graph(p,final,graph)
    if scope is not None:assert verify_graph(p,scope,graph)==x
    assert x['structural'] and all(x['samples'])
    return x
def witnesses():
    sched,calls=validate_frozen()
    out={}
    for uid,s in sched.items():
        b=getbundle(s);p=load(getplan(s)/'plan.json')
        phi=replace(tup(p['phi']),dict(zip(p['aps'],b['aps'])))
        assert allowed(phi,b['aps']) and size(phi)<=15
        root,children=named(phi)
        bindings={k:k for k in children} if s['task_kind']=='repair' else {}
        nodes={k:[k.rstrip('0123456789'),v] for k,v in children.items()}
        nodes.update({k:[k,[]] for k in b['aps']})
        graph=canonical((root,nodes,bindings),b['aps'])
        result=verify(s,graph)
        ast,stats=inspect_graph(b,p,graph,'M',len(b['aps'])+15)
        assert ast==phi and result['objective']==stats['cost_vector']
        if 'mask' in b['structure']:assert matches(b['structure']['mask'],phi)
        out[uid]=dict(reference=graph,checked_cost=result['objective'],training=len(result['samples']))
    save(OUT/'inventory/reference_witnesses.json',out)
    print('reference witnesses',len(out))
if __name__=='__main__':witnesses()
