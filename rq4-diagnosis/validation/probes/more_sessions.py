"""G0 inputs must have been pinned before G2. Never calls a learner."""
from pathlib import Path
import csv,json,hashlib,subprocess as sp,sys,os
from collections import Counter
O=Path(os.environ['O'])
H=Path('../history')
def load(p):return json.loads(p.read_bytes())
def sha(x):return hashlib.sha256(x).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def lines(p):
    a=p.read_bytes().splitlines(keepends=True)
    tail=a.pop() if a and not a[-1].endswith(b'\n') else None
    return list(map(json.loads,a)),sha(tail) if tail else None
def write(name,records):
    with open(name,'w') as f:
        w=csv.DictWriter(f,list(records[0]),lineterminator='\n')
        w.writeheader();w.writerows(records)

def inspect():
    a=[];m=[];notes={}
    for key,x in load(H/'old-private.json')['cases'].items():
        d=O/'vm/official/runs'/key
        r=load(d/'receipt.json')
        assert sha((d/'receipt.json').read_bytes())==x['receipt']
        assert r['files']=={str(p.relative_to(d)):hashlib.file_digest(p.open('rb'),'sha256').hexdigest() for p in d.rglob('*') if p.is_file() and p!=d/'receipt.json'}
        trace=(O/'out/public_inputs'/key[:-2]/'input.trace').read_bytes()
        assert sha(trace)==r['sha256']==x['input_sha']
        samples=[l.split('::')[0] for l in trace.decode().splitlines() if '::' in l]
        size=len(samples[0].split(';')[0].split(','));h=len(samples[0].split(';'))
        data=dict(key=key,kind=x['task'],prop=x['prop'],seed=x['seed'],receipt=x['receipt'],input=x['input_sha'],elapsedNs=x['elapsed_ns'],
                  deadline=x['deadline'],exit=x['exit'],kernelBytes=(d/'kernel').stat().st_size,AP=size,H=h,
                  maxTrue=max(z.count('1') for z in samples),maxFalse=max(z.count('0') for z in samples))
        if key.endswith('-A'):
            assert x['obs']['stack'] and not x['obs']['frame_count'] and not x['obs']['query_lines']
            assert 'ERR:Unknown exception occurred: java.lang.StackOverflowError' in (d/'stdout').read_text()
            a.append(dict(**data,error='StackOverflowError',direct='child task parsed, CLI error CSV before observer',frames=0,first='NA',last='NA',cycle='NA',queryRows=0,
                          mechanism='REPRODUCED ExprBinary.resolve:712 in CompModule.resolveFacts',historicalFrame='UNKNOWN',historicalBackend='UNKNOWN'))
            continue
        n=d/'out/native'
        b=load(n/'bounds.json');f=load(n/'target.json')
        sd,=n.glob('step-*')
        manifest=load(sd/'manifest.json')
        goals=load(sd/'goals.json')
        ev,te=lines(n/'events.jsonl');qs,tq=lines(sd/'queries.jsonl')
        prior=qs[-1];g=prior['candidate']['values']['gains']
        hi=[min(level['hi'],ceiling) for level,ceiling in zip(goals['levels'],[f['upper'][0],-max(f['E'],f['M']+f['D'])])]
        i=next(i for i in range(2) if g[i]<hi[i])
        header=ev[-1]['header']
        q=dict(kind='LEVEL',m=header[4],step=header[3],after=None,incumbent=None,locks=g[:i],threshold=(g[i]+hi[i]+1)//2)
        assert sha(canonical(q))==ev[-1]['payload'].split()[0]
        answers=[];wire=work=maintenance=verify=clauses=0
        for j,z in enumerate(ev[::2]):
            h0=z['header'];assert z['event']=='START'
            if h0[0] in ('BEGIN','APPEND'):clauses+=h0[11]
            a0=dict(message=h0[5],call=h0[6],op=h0[0],start=z['atNs'],lastVar=h0[10],clauseCount=clauses)
            if h0[0]=='ASK':
                assert sha(z['payload'].encode())==h0[12]
                qrow=qs[h0[6]-1] if 2*j+1<len(ev) else None
                query=qrow['query'] if qrow else q
                assert sha(canonical(query))==z['payload'].split()[0]
                a0.update(query=query,assumptions=len(z['payload'].split())-1,hash=sha(canonical(query)))
                if qrow:
                    a0.update(checkedNs=qrow['checkedNs'],gains=qrow['candidate']['values']['gains'])
                    verify+=qrow['verifyNs']
            if 2*j+1<len(ev):
                ret=ev[2*j+1];assert ret['event']=='RETURN'
                wire+=ret['atNs']-z['startedNs']-ret['workNs']
                if h0[0]=='ASK':work+=ret['workNs']
                else:maintenance+=ret['workNs']
                a0.update(status=ret['status'],workNs=ret['workNs'],returned=ret['atNs'])
            answers.append(a0)
        assert len(qs)==header[6]-1 and all(z['status']=='SAT' for z in qs)
        notes[key]=dict(events=answers,eventsTail=te,queriesTail=tq,layout=manifest['layout'],
            command=load(n/'command.json'),binding=manifest['requestId'],limits=hi,
            normalizedLengths='recorded separately',files={str(p.relative_to(n)):sha(p.read_bytes()) for p in n.rglob('*') if p.is_file() and p.suffix!='.cnf'})
        m.append(dict(**data,step=header[3],m=header[4],k=f['M']-1,active=prior['candidate']['values']['operatorAll'],
                     declaredSignatures=len(b['allocation']['signatures']),vars=header[10],clauses=clauses,assumptions=answers[-1]['assumptions'],
                     firstCheckedNs=qs[0]['checkedNs'],lastVerified=prior['checkedNs'],lastQuery=json.dumps(prior['query']),verified=len(qs),
                     incumbent=str(g),ceilings=str(hi),bits=str([len(x['bits']) for x in goals['levels']]),
                     lastEvidence='DIRECT ASK START',predicate='RECONSTRUCTED '+str(q),qid=answers[-1]['hash'],
                     preBeginNs=ev[0]['startedNs'],buildOnly='NA',transportOverheadNs=wire,knownSolveNs=work,loadAppendNs=maintenance,
                     verifyNs=verify,cleanup='NA',pendingStartNs=ev[-1]['atNs'],pendingBudgetMs=header[-1],pendingWork='UNKNOWN',
                     unassignedBeforePendingNs=ev[-1]['atNs']-wire-work-maintenance-verify-ev[0]['startedNs']))
    write('a-stack.csv',a);write('m-timeout.csv',m)
    Path('m-events.json').write_text(json.dumps(notes,indent=2))

def replay():
    dest=Path('extra');dest.mkdir(exist_ok=True)
    src=(O/'M/scripts/ReleaseSolver.java').read_text()
    src=src.replace('status=solve(data,ms,output);','status=solve(data,ms,output); System.err.println(id+" "+solver.getStat());')
    (dest/'ReleaseSolver.java').write_text(src)
    jar=str(O/'M/lib/AlloyMax-1.0.3.jar')
    sp.run(['javac','-cp',jar,str(dest/'ReleaseSolver.java')],check=True)
    for key in list(load(Path('m-events.json')))[-3:][::-1]:
        out=Path('sessions')/(key+'.json')
        if out.exists():continue
        n=O/'vm/official/runs'/key/'out/native'
        ev,_=lines(n/'events.jsonl')
        log=[]
        with (Path('sessions')/(key+'.stats')).open('w') as err:
            w=sp.Popen(['java','-Xms512m','-Xmx3g','-Xss16m','-cp',str(dest)+':'+jar,'ReleaseSolver'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=err)
            try:
                for j,x in enumerate(ev[::2]):
                    h=x['header']
                    payload=x['payload'].encode() if h[0]=='ASK' else (n/x['payload']).read_bytes()
                    assert sha(payload)==h[12]
                    frame=' '.join(map(str,h+[len(payload)])).encode()
                    w.stdin.write(frame+b'\n'+payload);w.stdin.flush()
                    ans=w.stdout.readline().decode().split()
                    assert ans[0]==sha(frame)
                    match=2*j+1==len(ev) or ans[1]==ev[2*j+1]['status'] and list(map(int,ans[4:]))==ev[2*j+1]['assignment']
                    log.append(dict(op=h[0],seq=h[5],header=ans[0],status=ans[1],reproducedWorkNs=int(ans[2]),matchesPriorProjection=match))
                    if not match:break
            finally:w.kill();w.wait()
        out.write_text(json.dumps(log,indent=2))
        print(key,log[-1],flush=True)
if __name__=='__main__':
    inspect()
    if '--sessions' in sys.argv:replay()
