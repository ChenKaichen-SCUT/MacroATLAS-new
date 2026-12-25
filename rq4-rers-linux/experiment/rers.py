"""Source-side, no learner or oracle imports."""
from base import *
sys.path.insert(0,str(Path('kit/survey').resolve()))
from survey_rers import source
from constructibility import norm,hole
from capacity import walks

types={'AP':'AP_same_channel','U':'swap_U','XCH':'exchange_operator_children'}
def reduce_ast(a):return a[0] if len(a)==1 else (a[0],*map(reduce_ast,a[1:]))
def edits(phi,kind):
    names={x:i for i,x in enumerate(ops(phi))}
    base=as_graph(phi,names)
    ps=[(k,j,v) for k,(a,cs) in base.items() if k!=0 for j,v in enumerate(cs)]
    def apply(changes):
        updated={k:(a,cs.copy()) for k,(a,cs) in base.items()}
        for p,i,v in changes:updated[p][1][i]=v
        b,active,below=graph_ast(0,updated)
        assert active==base.keys()
        return b,{x:below[k] for x,k in names.items()},changes
    if kind=='AP':
        for k,j,v in ps:
            if type(v)!=str:continue
            for s in sorted(atoms(phi)-{v}):
                if s[:2]==v[:2]:yield apply([(k,j,s)])
    if kind=='U':
        for k,(a,cs) in base.items():
            if k and a=='U' and cs[0]!=cs[1]:yield apply([(k,0,cs[1]),(k,1,cs[0])])
    if kind=='XCH':
        order=list(names)
        for i,x in enumerate(order[1:],1):
            for k,y in enumerate(order[i+1:],i+1):
                if x in parts(y) or y in parts(x):continue
                for a,c in enumerate(base[i][1]):
                    for b,d in enumerate(base[k][1]):
                        if c!=d and type(c)==type(d)==int:yield apply([(i,a,d),(k,b,c)])
def active(graph):
    lookup={v:False for v in graph}
    alive=set(lookup)
    while True:
        p={s for s in alive if any(t in alive for i,o,t in graph[s])}
        if p==alive:break
        alive=p
    seen={0};stack=[0];signals=set()
    while stack:
        for i,o,t in graph[stack.pop()]:
            if t in alive:
                signals.update([i,o])
                if t not in seen:seen.add(t);stack.append(t)
    return signals
def paths(graph,name,hidden=False):
    key='hidden-v1/'+name if hidden else name
    gen=random.Random(int(H(('rq4-source-only-v1/'+key).encode()),16))
    index={(s,i):k for k,(s,i) in enumerate((s,i) for s in sorted(graph) for i,o,t in graph[s])}
    verify=iter(walks(graph,key));rows=[]
    for it in range(1024):
        aim=gen.randrange(8,129)
        hist=collections.defaultdict(list);hist[0].append(0)
        st=[0];ev=[];ends=[];eids=[]
        for n in range(1,aim+1):
            if not graph.get(st[-1]):break
            i,o,t=gen.choice(graph[st[-1]])
            eids.append(index[st[-1],i]);st.append(t);ev.extend((i,o))
            if hist[t]:ends.append((n,t))
            hist[t].append(n)
        doc=dict(attempt=it,aim=aim,visited_steps=len(st)-1)
        if not ends:
            rows.append(doc|dict(skip='no repeat',states=st,events=ev,edges=eids));continue
        end,last=gen.choice(ends);j=gen.choice([v for v in hist[last] if v<end])
        ev=ev[:2*end];st=st[:end+1]
        assert (ev,2*j)==next(verify) and st[-1]==st[j] and j<end
        rows.append(doc|dict(states=st,events=ev,edges=eids[:end],entry=2*j,digest=obj([ev,j,st])))
    assert next(verify,None) is None
    return rows
def to_pool(paths,core,alpha):
    kept={};bycore={}
    for p in paths:
        if 'skip' in p:continue
        seq=p['events'];j=p['entry']
        c=short([e if e in core else '' for e in seq],j)
        bycore.setdefault(c,[]).append(p['attempt'])
        if c not in kept or p['digest']<kept[c]['digest']:kept[c]=p
    order={e:1<<i for i,e in enumerate(sorted(alpha))}
    pool=[];seen=set()
    for c,p in kept.items():
        w=short([order.get(e,0) for e in p['events']],p['entry'])
        assert w not in seen;seen.add(w)
        pool.append(dict(word=w,core=obj(c),attempt=p['attempt'],original=len(p['events']),origin=p['digest'],
                         raw_loop=obj(p['edges'][p['entry']//2:]),duplicates=bycore[c]))
    return pool
def devrows():
    # Five source-only calibration checks never added to the official ledger.
    return [('m54','p2','AP'),('m54','p11','AP'),('m41','p3','U'),('m24','p13','XCH'),('m183','p14','C')]
def main():
    tasks=[x for x in table('kit/anchors/tasks.csv') if x['track']=='RERS']
    info={(x['component'],x['property']):x for x in table('source/rebuilt/construction.csv')}
    mutes={(x['component'],x['property']):x for x in table('source/rebuilt/mutation-options.csv')}
    for m,p,block in devrows():
        s=info[m,p]['sketch_example'] if block=='C' else mutes[m,p][types[block]]
        tasks.append(dict(task=f'DEV-{m}-{p}-{block}',unit=m,property=p,kind='completion' if block=='C' else 'repair',track='RERS',block=block,subset='0',
               reference_digest=H(info[m,p]['reference'].encode()),stimulus_digest=H(s.encode())))
    counts=collections.Counter()
    for m in sorted({t['unit'] for t in tasks}):
        g,props,initial,ns,digest=source(Path('upstream/RERS_LTL')/(m+'.nusmv'))
        assert initial!='error'
        available=active(g)
        assert available==set(read(f'source/checked/{m}.json')['live_alphabet'])
        raw=paths(g,m)
        save('private/'+m+'-walks.json',raw)
        for (unit,pid),rs in itertools.groupby([t for t in tasks if t['unit']==m],lambda t:(m,t['property'])):
            rows=list(rs);record=info[unit,pid]
            rawf=norm(props[int(pid[1:])][2]);phi=reduce_ast(rawf)
            assert show(phi)==record['reference'] and len(ops(phi))<=15
            mask=hole(rawf)
            assert mask==record['sketch_example'] and mask.count('?')==1
            chosen={};alpha=atoms(phi)
            for row in rows:
                block=row['block']
                if block=='C':continue
                beta=mutes[m,pid][types[block]]
                choices=[z for z in edits(phi,block) if show(z[0])==beta]
                assert choices and len(ops(choices[0][0]))==len(ops(phi))
                chosen[block]=choices;alpha|=atoms(choices[0][0])
            alpha|=set(sorted(available-alpha,key=lambda x:(rank('extra',m,pid,x),x))[:2])
            pool=to_pool(raw,atoms(phi),alpha)
            assert len(pool)==int(record['unique_pos'])+int(record['unique_neg'])
            path=f'private/{m}-{pid}.json'
            save(path,dict(alpha=sorted(alpha),rows=pool))
            for row in rows:
                if row['block']=='C':
                    def conceal(f):
                        return [cut(phi,p) for p,z in positions(f) if show(cut(phi,p)).replace('?1','?')==mask]
                    mk,=conceal(phi)
                    task=build(row,phi,alpha,mask=mk)
                else:
                    zs=chosen[row['block']];b,back,change=zs[0]
                    task=build(row,phi,alpha,old=b,back=back)|dict(alternatives=len(zs),edit=change)
                task.update(pool=path)
                dest='source/development' if task['task'].startswith('DEV') else 'tasks'
                save(dest+'/'+row['task']+'.json',task)
                counts[dest,row['block']]+=1
        print(m,len(raw),'attempts',flush=True)
    print(counts)
def positions(f,p=''):
    yield p,f
    if type(f)!=str:
        for i,v in enumerate(f[1:]):yield from positions(v,p+'LR'[i])
if __name__=='__main__':main()
