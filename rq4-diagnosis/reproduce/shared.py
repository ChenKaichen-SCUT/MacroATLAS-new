import itertools, string, shutil, time, os
from logic import *
SYMS='G,F,!,U,&,|,->,X'
LABELS={v:k for k,v in OPS.items()}

def load(p):return json.loads(Path(p).read_bytes())
def hashof(x):return sha(compact(x).encode())
def fhash(p):return hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
def rank(m,i,kind,stage,id_):
    return hashof(['rq4-v1',m,i,kind,stage,id_]),compact(id_)
def equal(a,j,b,k):
    seen=set();x=y=0
    while (x,y) not in seen:
        seen.add((x,y))
        if a[x]!=b[y]:return False
        x=x+1 if x<len(a)-1 else j
        y=y+1 if y<len(b)-1 else k
    return True
def minimal(a,j):
    cycle=a[j:]
    for n in range(1,len(cycle)+1):
        if len(cycle)%n==0 and cycle[:n]*(len(cycle)//n)==cycle:break
    while j and a[j-1]==a[j+n-1]:j-=1
    b=a[:j+n]
    assert equal(a,len(a)-len(cycle),b,j)
    return b,j
def align(v,j,h):
    n=len(v);assert 0<=j<n<=h
    b=v+[v[j+(i-j)%(n-j)] for i in range(n,h)]
    jp=h-n+j
    assert equal(v,j,b,jp)
    return b,jp
def matches(a,b):
    if a=='?1':return True
    if isinstance(a,str) or isinstance(b,str):return a==b
    return len(a)==len(b) and a[0]==b[0] and all(matches(x,y) for x,y in zip(a[1:],b[1:]))
def allowed(a,aps):
    if isinstance(a,str):return a in aps
    return a[0] in OPS and len(a)==(2 if a[0] in ('G','F','X','!') else 3) and all(allowed(x,aps) for x in a[1:])
def rows(w):
    return ''.join(';'.join(','.join(x) for x in v)+'::'+str(j)+'\n' for _,j,v in w)
def text_for(w):return '---\n'.join(rows([z for z in w if z[0]==b]) for b in [True,False])+'---\n'
def readback(f,s=None,sketch=None):
    sys.path[:0]=[str(Path('M/method').resolve()),str(Path('S').resolve())]
    from release import frontend
    content=f.read_text();sections=content.split('---')
    assert len(sections)==6 and not sections[4].strip() and re.fullmatch(r'\[\d+\]',sections[3].strip()) and sections[2].strip()==SYMS
    q=frontend.load(f)[2];assert sorted(q['ops'])==sorted(OPS.values())
    text=text_for(q['traces']);assert content.startswith(text)
    def parse_atlas(a):
        return sp.check_output(['java','-cp',a+'/bin:'+a+'/bin/Atlas.jar','ReadTask',str(f)],text=True).strip().split()
    r=parse_atlas('A');assert r==parse_atlas('AO')
    assert r[:3]==[str(q['q']),sha(text.encode()),sha(sections[-1].strip().encode())]
    if s:
        from sample import Sample
        from sketch import Sketch
        t=Sample([],[],[]);t.readFromFile(str(s))
        assert t.alphabet==list(string.ascii_lowercase[:q['n']])
        assert [[flag,w.lasso_start,[''.join(map(str,x)) for x in w.vector]] for flag,ws in [(True,t.positive),(False,t.negative)] for w in ws]==q['traces']
        assert str(Sketch.convertTextToSketch(sketch))==sketch
    return q['traces'],r

def early(code,deadline,out,err,log):
    if deadline or ',TO,-' in out:return 'TIMEOUT'
    if re.search(r'OutOfMemoryError|MemoryError|std::bad_alloc|Out of memory: Killed process|oom-kill:',out+err+log,re.I):return 'OOM'
    if 'StackOverflowError' in out+err:return 'SOE'
    if re.search('Translation capacity|CapacityExceededException|translation too large',out+err,re.I):return 'TRANSLATION_CAPACITY'
    if code or 'ERR:' in out or 'Exception in thread' in out+err or 'Traceback (' in out+err:return 'ERROR'
    if not out.strip():return 'NO_OUTPUT'
    return None
def rawcheck(d):
    r=load(d/'receipt.json')
    assert r['files']=={str(f.relative_to(d)):fhash(f) for f in d.rglob('*') if f.is_file() and f!=d/'receipt.json'}
    return r
def decode_a(g):
    sigs=g['sigs']
    assert set(sigs['DAGNode'])==set(g['nodes'])
    labels={a:o for o,ids in sigs.items() if o in LABELS or re.fullmatch('x[0-9]+',o) for a in ids}
    names={key:ids[0] for key,ids in sigs.items() if re.fullmatch(r'(?:And|Or|Imply|Until|Neg|F|G|X)\d+',key) and len(ids)==1}
    nodes={}
    for token,(l,r) in g['nodes'].items():
        assert l or not r
        nodes[token]=(labels[token],[x for x in (l,r) if x])
    return g['root'],nodes,names
def decode_m(g):
    return g['root'],dict(enumerate(g['nodes'])),g['names']
def graph_ast(root,nodes):
    chain=set();done={}
    def walk(x):
        if x in done:return done[x]
        assert x not in chain
        chain.add(x)
        label,ls=nodes[x]
        assert len(ls)==(0 if label.startswith('x') else 1 if label in ('G','F','X','Neg') else 2)
        ans=(LABELS[label],*map(walk,ls)) if ls else label
        chain.remove(x);done[x]=ans
        return ans
    a=walk(root)
    reach=set(done)
    for n in nodes:walk(n)
    return a,reach
def score(nodes,names,reach,pairs):
    edges={(p,q) for p,(_,ls) in nodes.items() for q in ls}
    ap={l:n for n,(l,ls) in nodes.items() if not ls}
    ids=names|ap
    hits={(a,b) for a,b in pairs if ids[a] in reach and (ids[a],ids[b]) in edges}
    return ([len(hits)] if pairs else [])+[len(edges)],hits,edges
def word_events(v):
    assert all(s.count('1')<=1 for s in v)
    return ['x'+str(s.index('1')) if '1' in s else None for s in v]
