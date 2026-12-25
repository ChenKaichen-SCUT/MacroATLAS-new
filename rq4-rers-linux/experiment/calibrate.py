"""G6 source calibration. Independent signed-obligation and edge tableaux."""
from domain import *
from tableau import nonempty
from base import read,save,table
import sys
sys.path.insert(0,'kit/survey')
import survey_rers as second
def check():
    results={};manual={}
    group=sorted({(r['unit'],r['property']) for r in table('kit/anchors/tasks.csv') if r['subset']=='1'})
    for u,z in group:
        if u.startswith('m'):
            g,p,_,_,_=second.source(Path('upstream/RERS_LTL')/(u+'.nusmv'))
            raw=p[int(z[1:])][2]
            a=from_smv(u)[1][z];names=sorted(leaves(a));model=dot(u)
            checks={}
            assert not second.find(g,('&',raw,('!',raw)),True)
            for y in [False,True]:
                path=second.find(g,raw,y)
                assert path and second.replay(g,raw,path)==y
                v,j=from_inputs(model[1],path)
                assert eval_at(a,v,j)==y
                checks[str(y)]=path
            pair={'source':z,'tableau':checks,'tests':{}}
            for name,b in [('self',a),('opposite',('!',a))]:
                job=dict(domain='RERS',unit=u,property=z,aps=names,formula=b,reverse=False)
                ans=timed(job);assert ans['verdict']==('PASS' if name=='self' else 'FAIL') and replay(job,ans)
                pair['tests'][name]=[job,ans]
            results[u+'-'+z]=pair
        else:
            l=linux(u);a=l['phi'];b=l['beta']
            pair={}
            for name,f in [('self',l['abstract_new']),('previous',l['abstract_old'])]:
                job=dict(domain='Linux',unit=u,property=z,aps=l['public'],formula=f,reverse=True)
                ans=timed(job);assert replay(job,ans)
                alt=replace(f,l['signals'])
                other=[nonempty(('&',x,('!',y))) for x,y in [(alt,a),(a,alt)]]
                assert other==[ans['directions'][k]['status']=='WITNESS' for k in ['false_accept','false_reject']]
                assert ans['verdict']==('PASS' if name=='self' else 'FAIL')
                pair[name]=[job,ans,other]
            results[u+'-'+z]=pair
        print('calibrated',u,z,flush=True)
    assert len(results)==len(group)
    save('private/calibration/cross.json',results)
    return dict(blocks=len(group),rers=sum(u.startswith('m') for u,z in group),linux=sum(u.startswith('L') for u,z in group))
if __name__=='__main__':print(check())
