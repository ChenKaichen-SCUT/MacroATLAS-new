"""Explain recorded counterexamples after unblinding. Does not change scores.
At a differing pair with a common operator, descend into a child with
different truth. For G or F, use the first differing body along the orbit.
For strong Until, follow the two recurrences until the right operands differ
or the left operands differ with both right operands false. Equal current
operands at a differing Until imply false right, true left and differing Until
values at the successor. The two distinct truth values cannot persist around
an identical infinite suffix, since strong Until is the least fixed point.
A path identifies evidence on this word, not a unique cause.
"""
import argparse, collections, json, os, sys
from pathlib import Path
from check import rows, lines, csvbytes, ROOT

def explain(work):
    os.chdir(work)
    sys.path.insert(0,str(Path('experiment').resolve()))
    from oracle import frozen, replace, eval_at, leaves
    from linux_review import linux
    outcomes={r['slot']:r for r in rows('review/outcomes.csv')}
    decisions={r['index']['slot']:r['assessment'] for r in lines('verification/records.jsonl')}
    result=[]
    for w in rows('review/counterexamples.csv'):
        k=w['slot'];row=outcomes[k];m=decisions[k]
        spec=json.loads((Path('tasks')/(row['task']+'.json')).read_bytes())
        rev={'x'+str(i):ap for i,ap in enumerate(spec['aps'])}
        ref=frozen(spec['phi']);learned=replace(frozen(m['formula']),rev)
        if spec['track']=='Linux':
            z=linux(spec['unit'])
            assert replace(ref,z['signals'])==z['phi']
            ref=z['phi'];learned=replace(learned,z['signals'])
        aps=json.loads(w['aps'])
        v=[{atom for atom,b in zip(aps,x,strict=True) if b} for x in json.loads(w['values'])]
        j=int(w['entry']);n=len(v)
        def nxt(i):return i+1 if i+1<n else j
        def orbit(i):
            seen=set()
            while i not in seen:
                yield i
                seen.add(i);i=nxt(i)
        def val(tree,t):return eval_at(tree,v,j,t)
        def label(f):return f if type(f)==str else f[0]
        assert val(ref,0)==(w['reference']=='True') and val(learned,0)==(w['candidate']=='True')
        assert val(ref,0)!=val(learned,0)
        body=ref[1] if label(ref)=='G' else ref
        trigger=body[1] if label(body)=='->' else body[1][1] if label(body)=='|' and label(body[1])=='!' else None
        first_trigger='NA'
        if trigger is not None:
            first_trigger=next((i for i in (orbit(0) if label(ref)=='G' else [0]) if val(trigger,i)),'absent')
        x,y,i=ref,learned,0;path='';steps=[]
        while type(x)!=str and type(y)!=str and x[0]==y[0]:
            assert val(x,i)!=val(y,i)
            op=x[0]
            if op in ('F','G'):
                i=next(t for t in orbit(i) if val(x[1],t)!=val(y[1],t))
                p=1
            elif op=='X':i=nxt(i);p=1
            elif op=='U':
                i,p=next((t,b) for t in orbit(i) for b in [2,1] if val(x[b],t)!=val(y[b],t))
            else:p=next(b for b in range(1,len(x)) if val(x[b],i)!=val(y[b],i))
            path+='LR'[p-1];steps.append(op+'@'+str(i))
            x,y=x[p],y[p]
        assert val(x,i)!=val(y,i)
        def score(obj):return (-obj[0],) if len(obj)==1 else (obj[0],-obj[1])
        comp='NA'
        if 'cost' in m:
            base=score(json.loads(row['reference_cost']));now=score(m['cost'])
            comp='same' if now==base else 'better' if now>base else 'worse'
        result.append(dict(slot=k,task=row['task'],arm=row['arm'],tool=row['tool'],direction=w['direction'],
             reference_trigger_first=first_trigger,differing_path=path or 'root',path_steps=' '.join(steps),step=i,
             reference_node=label(x),candidate_node=label(y),reference_truth=int(val(x,i)),candidate_truth=int(val(y,i)),
             omitted_atoms=json.dumps(sorted(leaves(ref)-leaves(learned)),separators=(',',':')),
             additional_atoms=json.dumps(sorted(leaves(learned)-leaves(ref)),separators=(',',':')),
             objective_vs_reference_binding=comp,hidden=row['hidden'],hidden_errors=row['hidden_errors'],proof=w['proof']))
    assert {x['slot'] for x in result}=={k for k,r in outcomes.items() if r['verdict']=='FAIL'}
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('work',type=Path)
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    dest=args.output.resolve() if args.output else None
    rs=explain(args.work.resolve())
    if dest:
        with dest.open('xb') as f:f.write(csvbytes(rs))
    else:assert csvbytes(rs)==(ROOT/'verification/witness-paths.csv').read_bytes()
    print('Replayed',len(rs),'paths across',len({r["slot"] for r in rs}),'refuted deliveries.')

