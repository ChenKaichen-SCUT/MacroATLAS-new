"""Input generation on synthetic Boolean valuations. Never interacts with a running kernel."""
from base import *
def filedefs(path):
    toks=re.split('(?m)^([A-Z0-9_]+) *=',path.read_text())[1:]
    defs={}
    for a,s in zip(toks[::2],toks[1::2]):
        it=re.findall(r'[A-Za-z_0-9]+|[()]',s)[::-1]
        assert ''.join(it[::-1])==''.join(s.split()) and a not in defs
        def value():
            t=it.pop()
            if t=='(':
                r=expr();assert it.pop()==')'
                return r
            if t in ('always','not'):return ('G' if t=='always' else '!',value())
            assert t.isupper()
            return t
        def expr():
            z=value();seen=set()
            while it and it[-1]!=')':
                op=it.pop();seen.add(op)
                z=({'and':'&','or':'|','imply':'->','until':'U'}[op],z,value())
            assert len(seen)<=1
            return z
        defs[a]=expr();assert not it
    return defs
def trees(doc):
    def expand(defs,keep):
        out={}
        def visit(x,p=()):
            if type(x)!=str:return (x[0],*(visit(v,p) for v in x[1:]))
            if x in keep or x not in defs:return x
            assert x not in p
            if x not in out:out[x]=visit(defs[x],p+(x,))
            return out[x]
        for x in defs:visit(x)
        return out
    a,b=[filedefs(Path('upstream/snapshots')/(doc[v]+'.ltl')) for v in ['parent','commit']]
    d,e=[expand(y,set()) for y in [a,b]]
    shared={k:v for k,v in d.items() if e.get(k)==v and not any(h[0] in ['G','F','U','X'] for h in ops(v))}
    old,new=[expand(v,shared)['RULE'] for v in (a,b)]
    alpha=sorted(atoms(old)|atoms(new))
    raw=sorted(atoms(d['RULE'])|atoms(e['RULE']))
    return old,new,d['RULE'],e['RULE'],alpha,raw,shared

scenarios=['idle','normal','allow','no_reason','bad_wake','allowed_first','forbidden_first','next_lap','missing','current','simultaneous','edit','edit2','edit3','edit4']
def draw(case,i,raw,hidden):
    n=(2,3,4,6,8,12)[i%6];j=(i//6)%n
    stage=('hidden-v1','linux-pool') if hidden else ('linux-pool',)
    bits=''.join(bin(int(rank(*stage,case,i,c),16))[2:].zfill(256) for c in range((n*len(raw)+255)//256))
    rows=[set(k for k,b in zip(raw,bits[t*len(raw):(t+1)*len(raw)]) if b=='1') for t in range(n)]
    if i%4096<2048:return rows,j,'uniform'
    kind=scenarios[(i-2048)%len(scenarios)]
    shared={'RT','SLEEP','USER_THREAD'}
    for s in rows:s.discard('SLEEP')
    if kind=='idle':return rows,j,kind
    start=n-1 if kind=='next_lap' and j<n-1 else 0
    later=j if start else 1
    rows[start]=shared|{'FUTEX_WAIT'}
    def current(*xs):rows[start].update(xs)
    wake='WOKEN_BY_HARDIRQ'
    if kind in ['normal','next_lap']:rows[later].add(wake)
    if kind=='allow':rows[start]=shared|{'FUTEX_LOCK_PI'}
    if kind=='no_reason':rows[start]=shared|{wake}
    if kind in ['bad_wake','forbidden_first','simultaneous']:current('SCHEDULE_IN','WAKE')
    if kind=='forbidden_first':rows[later].add(wake)
    if kind in ['allowed_first','current','simultaneous']:current(wake)
    if kind=='allowed_first':rows[later].update(['SCHEDULE_IN','WAKE'])
    if kind=='missing':
        for s in rows:s.difference_update({'WAKE','SCHEDULE_IN','WOKEN_BY_HARDIRQ','WOKEN_BY_EQUAL_OR_HIGHER_PRIO','WOKEN_BY_NMI','ABORT_SLEEP','KTHREAD_SHOULD_STOP'})
    if kind.startswith('edit'):
        variant=scenarios.index(kind)-scenarios.index('edit')
        if case=='L1':rows[0]=shared|{'EPOLL_WAIT',wake}
        elif case=='L2':
            current('WAKE' if variant%2==0 else 'SCHEDULE_IN')
            rows[1].add(wake)
            rows[1].add('SCHEDULE_IN' if variant%2==0 else 'WAKE')
        elif case=='L3':
            rows[0]=shared|{wake,'CLOCK_NANOSLEEP','NANOSLEEP_TIMER_ABSTIME'}
            if variant:current('NANOSLEEP_CLOCK_'+['OTHER','MONOTONIC','TAI','REALTIME'][variant])
        elif case=='L4':
            if variant==0:rows[0]={'RT','SLEEP','SCHEDULE_IN','KERNEL_THREAD'}
            if variant==1:rows[0]=shared|{'TASK_IS_MIGRATION'}
            if variant==2:rows[0]=shared|{'TASK_IS_RCU'}
            if variant==3:current('KTHREAD_SHOULD_STOP','SCHEDULE_IN')
    return [s&set(raw) for s in rows],j,kind

def pool(d,hidden=False):
    case=d['case'];old,new,b,p,alpha,raw,defs=trees(d)
    entries=[];keys={};cells=collections.Counter()
    def add(rows,j,kind):
        n=len(rows)
        bits={x:sum(1<<i for i,v in enumerate(rows) if x in v) for x in raw}
        y=evaluate(p,bits,n,j)&1;z=evaluate(b,bits,n,j)&1
        vals=bits|{x:evaluate(v,bits,n,j) for x,v in defs.items()}
        assert (y,z)==(evaluate(new,vals,n,j)&1,evaluate(old,vals,n,j)&1)
        seq=[sum((vals[s]>>t&1)<<k for k,s in enumerate(alpha)) for t in range(n)]
        w=short(seq,j)
        item=dict(raw=[sorted(s) for s in rows],bits=seq,j=j,y=y,z=z,scenario=kind,grade='FORMAL_SYNTHETIC')
        i=len(entries);entries.append(item)
        if w not in keys:
            keys[w]=dict(attempt=i,word=w,origin=obj(item),core=obj(w),raw_loop=obj(item['raw'][j:]),original=n,scenario=kind,duplicates=[i])
            cells[str(y)+str(z)]+=1
        else:
            keys[w]['duplicates'].append(i)
            prev=entries[keys[w]['attempt']];assert (prev['y'],prev['z'])==(y,z)
            if kind.startswith('edit') and not prev['scenario'].startswith('edit'):
                keys[w].update(attempt=i,scenario=kind,origin=obj(item),raw_loop=obj(item['raw'][j:]),original=n)
    for i in range(4096):add(*draw(case,i,raw,hidden))
    if not hidden:
        proofs=read('source/checked/'+case+'.json')['cells']
        for k,q in sorted(proofs.items()):
            if cells[k]==0 and q['status']=='WITNESS':
                add([{x for x,t in zip(q['aps'],v) if t} for v in q['values']],q['entry'],'formal_witness')
        if min(cells['00']+cells['01'],cells['10']+cells['11'])<16:
            for i in range(4096,16384):add(*draw(case,i,raw,hidden))
        assert any(z['scenario'].startswith('edit') and z['y']!=z['z'] for z in entries)
    return entries,list(keys.values()),alpha
if __name__=='__main__':
    for doc in read('kit/anchors/linux.json'):
        case=doc['case']
        rows,keys,alpha=pool(doc)
        save(f'private/{case}-events.json',rows)
        path=f'private/{case}.json'
        save(path,dict(rows=keys,alpha=alpha))
        b,p,*_=trees(doc)
        for row in table('kit/anchors/tasks.csv'):
            if row['unit']!=case:continue
            task=build(row,p,alpha,mask=cut(p,doc['mask_child_path'])) if row['block']=='C' else build(row,p,alpha,old=b)
            task.update(pool=path)
            save('tasks/'+row['task']+'.json',task)
