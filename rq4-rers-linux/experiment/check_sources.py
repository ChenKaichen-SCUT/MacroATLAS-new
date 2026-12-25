"""Independent DOT/SMV provenance, full-language decisions and original witness review."""
from oracle import *
from collections import Counter
def rows(f):return list(csv.DictReader(open(f)))
def digest(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def readrows(f):return list(map(json.loads,Path(f).read_bytes().splitlines()))
def check(m):
    # Case tables are checked in their entirety, including error-only entries.
    n,edges,total=model=dot(m)
    a,props=from_smv(m)
    file=Path('upstream/RERS_LTL')/(m+'.nusmv')
    by={(x,i):(o,y) for x,i,o,y in edges}
    nxt={};table='';checked=0
    for l in file.open():
        line=l.strip()
        if line.startswith('next('):table=line.split(')')[0]
        if not line.startswith('state ='):continue
        s,_,v,_,i,_,signal,_,t=line.strip(';').split()
        assert s=='state' and i=='input'
        k=int(v),'i:'+signal
        if table=='next(state':
            assert k not in nxt;nxt[k]=int(t)
        else:
            y=nxt.pop(k);checked+=1
            if t=='error':assert k not in by
            else:assert by.pop(k)==('o:'+t,y)
    assert not nxt and not by and checked==total
    expected=next(e for e in rows('kit/survey/inventory/dot.csv') if e['component']==m)
    assert [int(expected[x]) for x in ['edges','nonerror_edges']]==[total,len(edges)]
    out=dict(unit=m,states=n,entries=total,nonerror=len(edges),live_alphabet=sorted(live(edges)),init=a,properties={})
    for pid,raw in props.items():
        rec=screen[m,pid]
        assert rec['init_output']==a and int(rec['states_declared'])==n and rec['sha256']==digest(file)
        norm=normalize(raw)
        assert spot.are_equivalent(spot.formula(infix(raw)),spot.formula(infix(norm)))
        assert len(set(g for _,g in locations(norm) if type(g)!=str))==int(rec['syntax_ops'])
        d=dict(ref=norm,raw=raw,equivalent=True,screen=rec['event_graph'])
        if (m,pid) in pairs:
            for k in ('pos','neg'):
                vs,j=from_inputs(edges,pairs[m,pid][k])
                assert eval_at(raw,vs,j)==eval_at(norm,vs,j)==(k=='pos')
        if rec['cohort']=='challenge' and a!='error':
            product=Product(model,leaves(raw))
            for q,formula in [('positive',raw),('negative',('!',raw))]:
                result=product.decide(formula)
                if result['status']=='WITNESS':
                    vs,j=witness(result)
                    assert eval_at(raw,vs,j)==eval_at(norm,vs,j)==(q=='positive')
                d[q]=result
            x,y=map(lambda z:d[z]['status']=='WITNESS',('positive','negative'))
            actual='BOTH' if x and y else 'POS_ONLY' if x else 'NEG_ONLY' if y else 'NO_RUN'
            assert actual==rec['event_graph'],(m,pid,actual,rec)
            d['decided']=actual
            d['wrapper_agrees']=(not y)==(rec['source_verdict']=='true')
        out['properties'][pid]=d
    for v in signals:
        if v['component']!=m:continue
        f=out['properties'][v['property']]['ref'];b=parsefun(v['mutant'])
        assert text(f)==v['reference']
        for signs,z in v['examples'].items():
            vs,j=from_inputs(edges,z)
            assert signs==''.join(str(int(eval_at(a,vs,j))) for a in [f,b])
    path=Path('source/checked')/(m+'.json')
    path.write_text(json.dumps(out,separators=(',',':'))+'\n')
    print(m,len(edges),Counter(x.get('decided','excluded') for x in out['properties'].values()),flush=True)
    return out
if __name__=='__main__':
    screen={(r['component'],r['property']):r for r in rows('source/rebuilt/screen.csv')}
    pairs={(e['component'],e['property']):e for e in readrows('kit/survey/output/witnesses.jsonl')}
    signals=readrows('kit/survey/output/all-signals.jsonl')
    Path('source/checked').mkdir(exist_ok=True)
    summary=[];statuses=Counter()
    for m in sorted({k[0] for k in screen},key=lambda a:int(a[1:])):
        x=check(m)
        ct=Counter(z['decided'] for z in x['properties'].values() if 'decided' in z)
        statuses.update(ct)
        summary.append(dict(unit=m,states=x['states'],entries=x['entries'],nonerror=x['nonerror'],init=x['init'],
              independently_decided=sum(ct.values()),both=ct['BOTH'],positive_only=ct['POS_ONLY'],negative_only=ct['NEG_ONLY'],
              special_comment=m in ('m65','m131','m132'),details_sha=digest('source/checked/'+m+'.json')))
    assert statuses==Counter(BOTH=234,POS_ONLY=289,NEG_ONLY=37) and sum(t['nonerror'] for t in summary)==43199
    with open('inventory/graphs.csv','w') as h:
        w=csv.DictWriter(h,summary[0]);w.writeheader();w.writerows(summary)
    print('independent classifications',statuses)
