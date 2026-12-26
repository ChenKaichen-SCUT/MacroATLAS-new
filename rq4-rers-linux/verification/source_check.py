"""Optional public replay after the non-scored input rebuild. No raw logs, tool code or learners."""
import csv, json, os, sys
from pathlib import Path
from check import ROOT, encode, lines, rows, sha, PLAN

def read(path):
    return json.loads(Path(path).read_bytes())

def main(work):
    os.chdir(work)
    sys.path.insert(0,str(Path('experiment').resolve()))
    from oracle import frozen, replace, eval_at, locations, infix
    from structure import graph, holes, cost
    from domain import replay, resolve
    from input_review import inspect
    assert __debug__ and sha(Path('prereg/freeze.jsonl').read_bytes())==PLAN
    slots=rows('inventory/frame/slots.csv')
    cex={(r['slot'],r['direction']):r for r in rows('review/counterexamples.csv')}
    plans=lines('prereg/freeze.jsonl')
    verified=set()
    legal=0
    witnesses=0
    for row,z,r in zip(slots,plans,lines('verification/records.jsonl'),strict=True):
        k=row['slot']
        assert k==z['slot']==r['index']['slot']
        t=read('tasks/'+row['task']+'.json')
        folder=Path('public_inputs')/z['pack_sha'][:24]
        b=read(folder/'common.json')
        assert sha(encode([b,t['aps']]))==z['pack_sha']
        if z['pack_sha'] not in verified:
            sel=read('sampling/'+row['task']+'.json')
            u=inspect(t,row['arm'],sel['packs'][row['arm']],folder,read(t['pool']),sel)
            assert u['pack_sha']==z['pack_sha']
            verified.add(u['pack_sha'])
        data=folder/('sketch.trace' if row['tool']=='S' else 'input.trace')
        h=sha(data.read_bytes())
        assert h==r['receipt']['trace']
        if row['tool']=='S':h=sha(encode([h,(folder/'argument.txt').read_text()]))
        assert h==z['input_sha']==r['receipt']['input_sha']
        dec=r['assessment']
        if dec['delivery']!='LEGAL':
            assert 'audit' not in r
            continue
        f=frozen(dec['formula'])
        spec=b['structure']
        if row['tool']=='S':
            holes(frozen(spec['mask']),f)
            assert cost(f)==dec['visible']<=b['q']
            for path,v in locations(f):
                if type(v)==str:assert v in b['aps'],path
                else:assert v[0] in b['operators'] and len(v)==(2 if v[0] in ['!','F','G','X'] else 3),path
        else:
            actual,detail=graph(dec['root'],dec['graph'],spec,b['aps'],b['q'],dec['actual_scope'])
            assert f==actual and detail['cost']==dec['cost']
            if row['tool']=='M':assert dec['declared']==detail['cost']
        assert len(b['traces'])==32
        for y,j,w in b['traces']:
            vals=[{ap for ap,bit in zip(b['aps'],step,strict=True) if bit=='1'} for step in w]
            assert eval_at(f,vals,j)==y
        job=dict(domain=t['track'],unit=t['unit'],property=t['property'],aps=t['aps'],
            formula=replace(f,dict(zip(b['aps'],t['aps'],strict=True))),reverse=bool(int(z['pack_sha'][-1],16)%2))
        assert sha(encode(job)+b'\n')==r['index']['queries']
        target,candidate,_,_=resolve(job)
        evidence=r['audit']
        result={a:evidence[a] for a in ['order','elapsed_ns','limit_s']}
        answers={}
        for side in result['order']:
            x,y=(target,candidate) if side=='false_reject' else (candidate,target)
            q=dict(evidence[side])
            q['formula']=infix(('&',x,('!',y)))
            assert q.pop('query_sha256')==sha(q['formula'].encode())
            if q['status']=='WITNESS':
                witness=cex[k,side]
                proof=q.pop('witness_sha256')
                q.update(domain=witness['domain'],reference=witness['reference']=='True',
                         candidate=witness['candidate']=='True',entry=int(witness['entry']),
                         first_wrong=0,aps=json.loads(witness['aps']),values=json.loads(witness['values']))
                if q['domain']=='model':
                    q.update(loop=q['entry']//2,states=json.loads(witness['states']),
                        edges=json.loads(witness['edges']),events=json.loads(witness['events']))
                assert sha(encode(q))==proof==witness['proof']
                witnesses+=1
            answers[side]=q
        states={v['status'] for v in answers.values()}
        result.update(directions=answers,verdict='FAIL' if 'WITNESS' in states else 'PASS' if states=={'EMPTY'} else 'UNKNOWN')
        assert sha(encode(result)+b'\n')==r['index']['reply']
        assert replay(job,result)
        legal+=1
    assert len(verified)==482 and witnesses==len(cex)
    print('Source replay OK.',len(verified),'packs,',len(slots),'input bindings,',legal,'legal ASTs,',witnesses,'counterexamples.')

if __name__=='__main__':main(Path(sys.argv[1]).resolve())

