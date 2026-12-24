import sys,os,subprocess as sp,hashlib,json
from pathlib import Path
from collections import Counter
def make(h,n,r,dense=False):
    a=[]
    for y in [True,False]:
        for i in range(r//2):
            w=[]
            for t in range(h):
                x=(0 if y else 5) if t==i+2 else (1+(t+i)%5 if t%2==0 else -1)
                w.append(','.join(str(int(u==x or dense and 1<=u<=2)) for u in range(n)))
            a.append(';'.join(w)+'::'+str(2*i))
        a.append('---')
    return '\n'.join(a)+'\nG,F,!,U,&,|,->,X\n---\n[15]\n---\n---\nfact { root in F\n root.l = x0 }\n'
assert make(228,6,32)==Path('control/large.trace').read_text()
sp.run(['javac','-cp','A/bin/Atlas.jar','Front.java'],check=True)
Path('front').mkdir(exist_ok=True)
out=[]
for h,n,r,dense,mod in [(228,6,32,0,x) for x in ['orig','n','f','nf']]+[(k,6,32,0,'orig') for k in (64,128,160,192,208,220)]+[(228,5,32,0,'orig'),(228,6,32,1,'orig'),(228,6,2,0,'orig'),(228,6,8,0,'orig')]:
    p=Path(f'front/{h}-{n}-{r}-{dense}')
    t=make(h,n,r,dense);p.write_text(t)
    q=sp.run(['java','-Xms512m','-Xmx4g','-XX:MaxJavaStackTraceDepth=12000','-cp','.:A/bin/Atlas.jar','Front',str(p),mod],capture_output=True,text=True)
    z=q.stdout+q.stderr
    Path(f'{p}.{mod}.txt').write_text(z)
    frames=[x.strip() for x in z.splitlines() if x.strip().startswith('at ')]
    counts=[x.split('::')[0].count('1') for x in t.splitlines() if '::' in x]
    out.append(dict(h=h,n=n,r=r,dense=dense,change=mod,input=hashlib.sha256(p.read_bytes()).hexdigest(),
        script=hashlib.sha256(Path(str(p)+'.als').read_bytes()).hexdigest(),positive=max(counts),negative=h*n-min(counts),
        rc=q.returncode,SOE='StackOverflowError' in z,stages=q.stdout.splitlines(),first=frames[:5],last=frames[-6:],
        top=Counter(frames).most_common(10),frames=len(frames)))
    print(p,mod,out[-1]['SOE'],q.returncode,len(frames),flush=True)
    Path('front.json').write_text(json.dumps(out,indent=2))
