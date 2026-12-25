from domain import *
from judge import judge
from structure import graph,audit
from base import read,save,table,obj
from input_review import equal
from trials import cases
from tableau import nonempty
import tempfile,shutil,copy,sys
sys.path.insert(0,'kit')
import check_ledger as ledger
def test(tag):
    rows=[]
    def expect(name,source,actual,expected):
        assert actual==expected,(name,actual,expected)
        rows.append(dict(test=name,source=source,actual=actual,expected=expected))
    def reject(name,source,fn):
        try:fn()
        except (AssertionError,ValueError,KeyError,IndexError):expect(name,source,'REJECT','REJECT');return
        raise AssertionError(name)
    e='i:a_b';o='o:none'
    f=('&',e,('X',o));w=[{e},{o}]
    for k,v in enumerate([w,[{e,o},{'i:b'}],w[::-1],[{e}],[{'i:a'},{'i:b'},{o}]]):
        expect('alternation '+str(k),[f,list(map(sorted,v))],eval_at(f,v,0),not k)
    expect('invisible step','zero then x',eval_at(('X','x'),[set(),{'x'}],1),True)
    fake=[(0,e,o,1),(1,e,o,2),(2,e,o,2)]
    reject('projected fake loop',fake,lambda:walk(fake,[0,1],1))
    for x,j,y,k in [([1],0,[1]*3,2),([1,2,3],1,[1,2,3,2,3],3),([2,3,2,3],0,[2,3,2,3,2],3)]:
        expect('H period',[x,j,y,k],equal(x,j,y,k)>0,True)
    reject('shifted period',[1,2,3],lambda:equal([1,2,3],1,[1,2,3],0))
    until=('U','a','b')
    for vv,k,y in [([1],0,False),([2],0,True),([2,1],1,True),([1,0,2],0,False)]:
        v=[set(s for i,s in enumerate('ab') if n>>i&1) for n in vv]
        expect('strong until',[vv,k],eval_at(until,v,0,k),y)
    for i in [0,1]:
        a,b=['x0','x1'][::1-2*i]
        g={'G0':['G',['And0']],'And0':['&',['Until0','Until0']],'Until0':['U',[a,b]],'X0':['X',['x0']]}
        spec=dict(root='G0',fixed='And0',names={k:v[0] for k,v in g.items()},all_required=False,
                  pairs=[['G0','And0'],['And0','Until0'],['Until0','x0'],['Until0','x1'],['X0','x0']])
        def run(graph_data=g,names=['x0','x1']):return graph('G0',graph_data,spec,names,4)
        root,d=run()
        expect('same edge different direction',g,[d['cost'],d['detached'],eval_at(root,[{'x1'}],0)],[[4,5],1,i==0])
        reject('missing singleton',g,lambda:run({k:v for k,v in g.items() if k!='X0'}))
        reject('AP nonbijection',g,lambda:run(g,['x0','x0']))
        spec['all_required']=True
        reject('detached old RERS',spec,run)
    trials=0
    for n in (1,2,3):
        for word in itertools.product(range(4),repeat=n):
            vs=[{s for i,s in enumerate('ab') if x>>i&1} for x in word]
            for j in range(n):
                for formula in [until,('X',until),('G',('F','b')),('F',('G','a')),('U',('!','a'),('X','b'))]:
                    # Auxiliary time markers force exactly the chosen lasso.
                    def combine(v):
                        if len(v)==1:return v[0]
                        return ('&',v[0],combine(v[1:]))
                    constraints=['t0']
                    for t,row in enumerate(vs):
                        literals=[x if x in row else ('!',x) for x in 'ab']
                        constraints.append(('G',('->','t'+str(t),combine([*literals,('X','t'+str(t+1 if t+1<n else j))]))))
                    assert eval_at(formula,vs,j)==nonempty(('&',combine(constraints),formula))
                    trials+=1
    expect('bounded exhaustive lasso vs tableau','n<=3, two AP, five formulae',trials,1140)
    for file in ['source/development/DEV-m54-p2-AP.json','tasks/Linux-L4-sleep-HIST.json']:
        t=read(file);a=frozen(t['phi']);p=t['aps'][0];d=audit(t)
        if t['track']=='Linux':
            expect('L4 old objects outside root',file,d['detached']>0,True)
            l=linux(t['unit']);m=dict(l['signals'])
            k=next(iter(m));m[k]=('!',m[k])
            expect('tamper inline',k,(replace(l['abstract_new'],m),replace(l['abstract_old'],m))==(l['phi'],l['beta']),False)
        for val,name,expected in [(a,'reference','PASS'),(('!',('!',a)),'different syntax','PASS'),(('|',p,('!',p)),'top','FAIL'),(('&',p,('!',p)),'bottom','FAIL')]:
            job=dict(domain=t['track'],unit=t['unit'],property=t['property'],formula=val,aps=t['aps'],reverse=True)
            r=timed(job)
            assert replay(job,r)
            expect('both classes '+name,[job,r],r['verdict'],expected)
            if name=='top':
                altered=copy.deepcopy(r)
                bad=altered['directions']['false_accept']
                bad['values']=[[0]*len(bad['aps']) for _ in bad['values']]
                bad['candidate']=False
                reject('corrupt witness',altered,lambda:replay(job,altered))
        expect('deadline',job,timed(job,0)['verdict'],'UNKNOWN')
    narrow=read('source/checked/L3.json')
    expect('clock constraint narrows domain','L3',[narrow['narrow']['status'],narrow['cells']['10']['status']],['EMPTY','WITNESS'])
    expect('missing direction','empty',verdict({'false_accept':dict(status='EMPTY')}),'UNKNOWN')
    expect('one known refutation','cex',verdict({'false_reject':dict(status='WITNESS')}),'FAIL')
    expect('Linux multiple true bits','11',eval_at(('&','a','b'),[{'a','b'}],0),True)
    b=dict(cases())['multi']
    with tempfile.TemporaryDirectory() as td:
        for tool,code in [('A','SOE'),('S','NO_OUTPUT'),('M','TIMEOUT')]:
            d=Path(td)/tool
            shutil.copytree(Path('evidence')/(tag+'-0')/'runs'/('multi-'+tool),d)
            if tool=='A':(d/'stderr').write_text('Exception in thread "main" java.lang.StackOverflowError')
            if tool=='S':(d/'out/formula.json').unlink();(d/'stdout').write_text('SAT\n')
            if tool=='M':save(d/'receipt.json',read(d/'receipt.json')|dict(deadline=True))
            expect('native failure',tool,judge(d,b)['delivery'],code)
    slots=ledger.original()
    plan=[dict(slot=r['slot'],action='RUN',reason='',same_as='',pack_sha=obj([r['task'],r['arm']]),input_sha=obj([r['task'],r['arm'],r['tool']=='S']),data_proof_sha=obj([r['task'],r['arm'],'source'])) for r in slots]
    ledger.plan_check(plan)
    reject('one missing','test ledger',lambda:ledger.plan_check(plan[:-1]))
    reject('duplicate slot','test ledger',lambda:ledger.plan_check([plan[1],*plan[1:]]))
    idx=next(i for i,s in enumerate(slots) if s['tool']=='M')
    changed=copy.deepcopy(plan);changed[idx]['input_sha']=obj(0)
    reject('one side','test ledger',lambda:ledger.plan_check(changed))
    expect('modified then filled','external hash',obj(plan)==obj(changed),False)
    rec=[dict(slot=z['slot'],input_sha=z['input_sha'],receipt_sha=obj('same'),elapsed_ns=1500,delivery='ERROR',false_accept='NA',false_reject='NA',verdict='NA',evidence_sha=obj(z)) for z in plan]
    reject('duplicate receipt','test ledger',lambda:ledger.results_check(rec,plan))
    save('private/calibration/faults.json',rows)
    print('G6 fault groups',len(rows),'microchecks',trials)
if __name__=='__main__':test(sys.argv[1])
