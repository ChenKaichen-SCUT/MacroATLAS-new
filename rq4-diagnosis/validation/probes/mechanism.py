"""Same synthetic CNF and assumption variants on the historical build, outside dispatch."""
from pathlib import Path
import os,sys,json,hashlib,subprocess as sp,re
sys.path.insert(0,'M/method')
sys.path.insert(0,os.environ["P"]+"/scripts")
from release import encoding,domain,frontend
from audit5 import retention
from audit5.active import derive
def digest(b):return hashlib.sha256(b).hexdigest()
def evaluate(source,scenario):
    n=source.split('::')[0].count(',')+1
    p=frontend.compile_bytes(json.dumps(dict(schema=1,B=n+4,trace="probe.trace")).encode(),source.encode())
    a=domain.allocate(p)
    pr=encoding.construct(p,a,a['effective'])
    f=derive(p,a,domain.bound(p,a))
    f['k']=f['M']-1
    s=f['retention'];c=pr.c
    top=s['P']
    old={x['priority']:x for x in pr.levels}
    size=len(c.defs)
    b=retention.layer(f,4,"FEASIBLE",top,True,None)
    goal=retention.propagate(pr,s,b)
    bad=pr.query_literals(dict(kind="LEVEL",step=1,m=4,after=None,incumbent=None,locks=[top],threshold=-top+1))
    simple=pr.query_literals(dict(kind="LEVEL",step=1,m=4,after=None,incumbent=None,locks=[],threshold=top))
    forced=retention.propagate(pr,s,retention.layer(f,4,"FEASIBLE",top,False,None))
    raw,count=c.cnf(1)
    out=[]
    for label,assumptions in [('open',[]),('capped',goal),('level-full',simple),('per-pair',forced),('level-cheaper',bad),('level-cheaper-redundant',bad+forced)]:
        seq=[]
        ident=digest(raw)
        for i,(op,z) in enumerate([('BEGIN',raw),('ASK',' '.join([digest(label.encode()),*map(str,assumptions)]).encode()),('END',b'')],1):
            h=[op,ident,ident,1,4,i,int(op=='ASK'),ident,ident,int(i==1),len(c.defs)-1,count if i==1 else 0,digest(z),20000,len(z)]
            seq.extend([' '.join(map(str,h)).encode()+b'\n',z])
        q=sp.run(['java','-Xmx3g','-Xss16m','-cp','sessions:M/lib/AlloyMax-1.0.3.jar','ReleaseSolver'],input=b''.join(seq),capture_output=True,check=True)
        r=q.stdout.decode().splitlines()[1].split()
        stat={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',q.stderr.decode())}
        out.append(dict(variant=label,status=r[1],workNs=int(r[2]),assumptions=assumptions,stats=stat))
    return dict(source=source,cnf=ident,rows=out,condition=b,vars=len(c.defs)-1,clauses=count,base=size-1,goalWidths=list(map(lambda row:len(row['bits']),pr.levels)))
source="""1,1::0
---
0,0::0
---
F,G,&,|
---
[4]
---
---
one sig H extends And {}
one sig B extends Or {}
one sig C extends F {}
one sig J extends G {}
fact { root=H
 H in root.*(l+r) B in root.*(l+r) C in root.*(l+r) J in root.*(l+r)
 maxsome[2] subDAG[root] & (H->B + H->C + B->C + B->J + C->x0 + J->x1) }
"""
out=[evaluate(source,'attainable'),evaluate(source.replace('1,1::','1,0::').replace('B extends Or','B extends And'),'infeasible full')]
Path("mechanism.json").write_text(json.dumps(out,indent=2))
for trial in out:print([(v["variant"],v["status"],v["stats"].get('conflicts')) for v in trial["rows"]])
