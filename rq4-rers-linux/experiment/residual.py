"""Description-only probes. Invoked after all arm selections have been fixed."""
from domain import *
from rers_check import ranked
import os,sys
def load(p):return json.loads(Path(p).read_bytes())
def oneunit(u):
    unit,status=u,collections.Counter()
    if unit.startswith('m'):
        model=dot(unit)
        _,props=from_smv(unit)
    else:lin=linux(unit)
    for path in sorted(Path('tasks').glob('*-'+u+'-*.json')):
        task=load(path);name=task['task'];matrix=load('sampling/'+path.name)
        output=[];aps=task['aps']
        for arm,rec in sorted(matrix['packs'].items()):
            if arm[0]!='D':continue
            excluded=0
            for i in rec['ids']:excluded|=int(matrix['labels'][i]['hits'],16)
            for tag,ix in rec['probes'].items():
                group=[i for i,h in enumerate(matrix['H']) if tag in h['tags'] and not excluded>>i&1]
                order=sorted(group,key=lambda i:ranked('residual',name,arm,matrix['H'][i]['id']))
                assert order[:2]==ix
                for i in ix:
                    h=matrix['H'][i];ast=replace(frozen(h['formula']),{'x'+str(k):p for k,p in enumerate(aps)})
                    job=dict(domain=task['track'],unit=u,property=task['property'],aps=aps,formula=ast,reverse=False)
                    src=(props[task['property']],ast,model,aps) if unit.startswith('m') else (lin['phi'],replace(ast,lin['signals']),None,lin['raw'])
                    r=timed(job,10,src)
                    w={'PASS':'EQUIVALENT','FAIL':'COUNTEREXAMPLE','UNKNOWN':'UNKNOWN'}[r['verdict']]
                    status[w]+=1
                    output.append(dict(arm=arm,family=tag,h=h['id'],decision=w,query=job,result=r))
        Path('private/residual/'+path.name).write_text(json.dumps(output,separators=(',',':'))+'\n')
    print(u,dict(status),flush=True)
    return status
if __name__=='__main__':
    Path('private/residual').mkdir(exist_ok=True)
    units=sorted({x['unit'] for x in csv.DictReader(open('kit/anchors/tasks.csv'))})
    # No simultaneous learners. These are host-side independent domain checks.
    for unit in units:oneunit(unit)
