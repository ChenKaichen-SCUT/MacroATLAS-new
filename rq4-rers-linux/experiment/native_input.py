"""Offline format audit. No learning or satisfiability entry points in this process."""
from pathlib import Path
import sys,subprocess as sp,string,json,hashlib
sys.path[:0]=[str(Path('S').resolve()),str(Path('M/method').resolve())]
from release import frontend
from sample import Sample
from sketch import Sketch
from helping_functions import reduce_sample
def equal(w,j,v,k):
    x=y=0;seen=set()
    while (x,y) not in seen:
        assert tuple(map(int,w[x]))==v[y]
        seen.add((x,y))
        x=x+1 if x+1<len(w) else j
        y=y+1 if y+1<len(v) else k
def hashof(s):return hashlib.sha256(s.encode()).hexdigest()
paths=sorted(Path('public_inputs').glob('*/input.trace'))
def java(n):
    return sp.check_output(['java','-cp','/tmp:'+n+'/bin/Atlas.jar','ReadColumns',*map(str,paths)],text=True).splitlines()
rs=java('A')
assert rs==java('AO')
out={}
for p,line in zip(paths,rs,strict=True):
    bundle=json.loads((p.parent/'common.json').read_bytes());words=bundle['traces']
    parts=p.read_text().split('---\n')
    sample='---\n'.join(parts[:2])+'---\n'
    assert line.split()==[str(bundle['q']),hashof(sample),hashof(parts[-1].strip())]
    raw,data,dag=frontend.load(p)
    assert dag['traces']==words and dag['n']==len(bundle['aps']) and dag['q']==bundle['q']
    assert set(dag['ops'])==set(frontend.SYMBOLS.values())
    info=dict(ATLAS=line,M_scope=dag['B'],M_ops=dag['ops'])
    if 'mask' in bundle['structure']:
        s=Sample([],[],[]);s.readFromFile(str(p.parent/'sketch.trace'))
        arg=(p.parent/'argument.txt').read_text()
        assert s.alphabet==list(string.ascii_lowercase[:dag['n']])
        assert [[y,z.lasso_start,[''.join(map(str,x)) for x in z.vector]] for y,seq in [(1,s.positive),(0,s.negative)] for z in seq]==words
        tree=Sketch.convertTextToSketch(arg)
        assert str(tree)==arg
        size=tree.treeSize();assert size<30
        reduce_sample(s)
        for (_,j,v),trace in zip(words,s.positive+s.negative,strict=True):
            equal(v,j,trace.vector,trace.lasso_start)
        info.update(S_treeSize=size,S_maximum=30,strict_upper=True,after_reduction=[[t.length,t.lasso_start] for t in s.positive+s.negative])
    out[p.parent.name]=info
Path('inventory/native-parse.json').write_text(json.dumps(out,sort_keys=True)+'\n')
print('native parsers',len(out),sum('S_treeSize' in z for z in out.values()))
