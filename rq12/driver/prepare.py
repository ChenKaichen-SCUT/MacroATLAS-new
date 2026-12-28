import sys,csv,json,time,shutil,collections
from pathlib import Path
from hashlib import sha256
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root/'concrete'))
from source import parse,formula,identity
def sha(b): return sha256(b).hexdigest()
def dump(p,x): p.write_text(json.dumps(x,separators=(',',':'))+'\n',encoding='utf8')
def render(r): return ';'.join(','.join(bits) for bits in r[3])+'::'+str(r[2])
def prepare():
    counts=collections.Counter(); start=time.monotonic_ns()
    for t in csv.DictReader((root/'plan/tasks.csv').open()):
        d=root/'inputs'/t['task_id']; d.mkdir(parents=True,exist_ok=True)
        raw=(Path(sys.argv[1])/'benchmark'/t['relative_path']).read_bytes()
        assert sha(raw)==t['original_sha256']
        result=parse(raw); v=result['inv']; n=v['n']; rows=v['rows']; track='constrained' if v['facts'] else 'plain'
        assert track==t['track'] and t['objective']==v['objective'] and v['depth'].isdigit()
        assert len(v['caps'])==len(set(v['ops'])-{'prop'})
        if track=='constrained':
            assert result['expected'] and t['sketch'] and n<=26
            for f in result['expected']: formula(f)
        (d/'original.trace').write_bytes(raw)
        common='\n---\n'.join('\n'.join(render(r) for r in rows if r[1]==p) for p in [True,False])+'\n---\n'
        f=(common+','.join(v['ops'])+'\n---\n'+v['depth']+'\n---\nNone').encode()
        (d/'flie.trace').write_bytes(f)
        alpha={}; reverse={}; hs=None
        if track=='constrained':
            alpha={'x'+str(i):chr(i+97) for i in range(n)}
            reverse={letter:key for key,letter in alpha.items()}; assert len(reverse)==n
            s=(common+'---\n'+','.join(alpha.values())).encode()
            (d/'sketch.trace').write_bytes(s); hs=sha(s)
        meta=dict(**t,inventory=identity(v),n=n,aps=['x'+str(i) for i in range(n)],ops=v['ops'],depth=v['depth'],
              npos=sum(r[1] for r in rows),nneg=sum(not r[1] for r in rows),q=v['q'],C=v['C'],final_scope=n+v['C'],
              enabled_caps=v['caps'],decl=v['decl'],facts=v['facts'],changes=v['changes'],program_sha=result['program_sha'],
              program_present=result['program_present'],tools='MAFS' if hs else 'MAF',F_sha=sha(f),S_sha=hs,to_s=alpha,from_s=reverse,
              shape=[[line,sign,len(bits),j] for line,sign,j,bits in rows],mixed_lengths=len(set(len(r[3]) for r in rows))>1)
        dump(d/'meta.json',meta); dump(d/'concrete-spans.json',[result['lines'],result['tokens']])
        counts[track]+=1; counts[v['objective']]+=1; counts['row_count']+=len(rows)
        counts['adjusted']+=len(v['changes']); counts['mixed']+=int(meta['mixed_lengths'])
    assert [counts[k] for k in ('plain','constrained','minE','maxR_minE')]==[485,138,603,20]
    counts['format_ns']=time.monotonic_ns()-start
    dump(root/'protocol'/'conversion.json',counts); print(counts)
if __name__=='__main__': prepare()
