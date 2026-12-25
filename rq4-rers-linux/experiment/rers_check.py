from oracle import *
from structure import audit
from fractions import Fraction
from math import comb
def get(f):return json.loads(Path(f).read_bytes())
def canon(rows,j):
    # Enumerate possible loop divisors, then pull back one step while valid.
    p=next(k for k in range(1,len(rows)-j+1) if (len(rows)-j)%k==0 and all(a==rows[j+(i%k)] for i,a in enumerate(rows[j:])))
    while j>0 and rows[j-1]==rows[j-1+p]:j-=1
    return rows[:j],rows[j:j+p]
def ranked(*args):
    return hashlib.sha256(json.dumps(['rq4-rers-linux-v1',*args],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def main():
    summary={}
    construction={(s['component'],s['property']):s for s in csv.DictReader(open('kit/survey/output/construction.csv'))}
    signs={(z['component'],z['property'],z['mutation']):z for z in csv.DictReader(open('kit/survey/output/all-signals.csv'))}
    official=[s for s in csv.DictReader(open('kit/anchors/tasks.csv')) if s['track']=='RERS']
    tasks=[get('tasks/'+x['task']+'.json') for x in official]+[get(p) for p in sorted(Path('source/development').glob('*.json'))]
    assert all(all(t[k]==v for k,v in a.items()) for a,t in zip(official,tasks))
    for m in sorted({t['unit'] for t in tasks}):
        model=dot(m);edges=model[1];trans={(s,a):(o,t) for s,a,o,t in edges}
        raw=get('private/'+m+'-walks.json')
        assert len(raw)==1024
        for j,p in enumerate(raw):
            st=p['states'];ev=p['events']
            assert st[0]==0 and p['attempt']==j and len(st)*2==len(ev)+2 and 8<=p['aim']<=128
            for i in range(len(st)-1):assert trans[st[i],ev[2*i]]==(ev[2*i+1],st[i+1])
            if 'skip' not in p:assert p['entry']%2==0 and 0<=p['entry']<len(ev) and st[p['entry']//2]==st[-1]
        original=from_smv(m)[1]
        for pid in sorted({t['property'] for t in tasks if t['unit']==m}):
            group=[t for t in tasks if (t['unit'],t['property'])==(m,pid)]
            phi=normalize(original[pid]);core=leaves(phi)
            expected=set(core)
            for t in group:
                if 'beta' in t:expected|=leaves(frozen(t['beta']))
            expected.update(sorted(live(edges)-expected,key=lambda x:ranked('extra',m,pid,x))[:2])
            pool=get(group[0]['pool'])
            assert sorted(expected)==pool['alpha']
            bits={a:1<<i for i,a in enumerate(pool['alpha'])}
            vals=[];keys=set();seen=[];x=construction[m,pid]
            for w in pool['rows']:
                p=raw[w['attempt']];seen.extend(w['duplicates'])
                assert p['digest']==min(raw[i]['digest'] for i in w['duplicates'])
                def coreword(z):return frozen(canon([u if u in core else '' for u in z['events']],z['entry']))
                c=coreword(p);assert c not in keys and all(coreword(raw[h])==c for h in w['duplicates']);keys.add(c)
                assert frozen(canon([bits.get(u,0) for u in p['events']],p['entry']))==frozen(w['word'])
                v=[{e} for e in p['events']];j=p['entry']
                y=eval_at(original[pid],v,j)
                assert eval_at(phi,v,j)==y
                vals.append((v,j,int(y)))
            assert sorted(seen)==[i for i,t in enumerate(raw) if 'skip' not in t]
            pos=sum(r[2] for r in vals);neg=len(vals)-pos
            assert (pos,neg)==(int(x['unique_pos']),int(x['unique_neg'])) and min(pos,neg)>=16
            for t in group:
                assert frozen(t['phi'])==phi
                assert t['aps']==sorted(expected,key=lambda x:ranked('ap','RERS',m,pid,x))
                check=summary[t['task']]=dict(reference=audit(t),positive=pos,negative=neg)
                if 'beta' not in t:continue
                b=frozen(t['beta'])
                typ={'AP':'AP_same_channel','U':'swap_U','XCH':'exchange_operator_children'}[t['block']]
                cells=collections.Counter(str(y)+str(int(eval_at(b,v,j))) for v,j,y in vals)
                r=signs[m,pid,typ]
                assert all(cells[i+j]==int(r['ref'+i+'_old'+j]) for i in '01' for j in '01')
                assert len(cells)>=3
                miss=Fraction(comb(cells['11'],16)*comb(cells['00'],16),comb(pos,16)*comb(neg,16))
                check.update(cells=cells,miss=str(miss),miss_rate=float(miss))
        print(m,len(summary),flush=True)
    assert len(summary)==245
    Path('inventory/rers-embedding.json').write_text(json.dumps(summary,sort_keys=True,separators=(',',':'))+'\n')
if __name__=='__main__':main()
