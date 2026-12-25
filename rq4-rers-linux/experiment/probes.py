"""Cold micro-problems, original vs observer, exact invocation, negative binding."""
from trials import cases
from judge import *
from base import save, obj,H
from pathlib import Path
import sys
def checks(tag):
    root=Path('evidence')/(tag+'-0')/'runs'
    manifest=read(Path(tag)/'calls.json');plan=manifest['calls'];assert manifest['probe'] and obj(plan)==manifest['digest']
    assert {p.name for p in root.iterdir()}=={p['slot'] for p in plan}
    doc=dict(calls=plan,guests={},observer=[],input=dict(cases()))
    bundle=sha('vm/stage-'+tag+'/root/build.json')
    for j,p in enumerate(plan):
        k=p['slot'];d=root/k;r=read(d/'receipt.json')
        assert r['denied']>=9 and r['uid']==3000+j and r['bundle']==bundle and not r['deadline'] and not r['exit_code']
        assert all(r[z]==v for z,v in p.items())
        assert all(sha(d/f)==h for f,h in r['files'].items())
        assert r['plan']==manifest['digest'] and sha(d/'input.trace')==p['trace']
        doc['guests'][k]=dict(receipt=sha(d/'receipt.json'),denied=r['denied'],elapsed_ns=r['elapsed_ns'])
    for name,b in cases():
        d=root/(name+'-M')
        m=judge(d,b)
        assert m['delivery']=='LEGAL' and m['certificate']=='VERIFIED'
        doc['guests'][name+'-M']['verification']=m
        doc['guests'][name+'-M']['different_name_same_bytes']=ck=certificate(d,'immutable.trace')
        assert ck['exit']==1 and 'Invalid external bytes' in ck['stderr']
        cross=certificate(d,source=root/(('shared' if name=='multi' else 'multi')+'-M')/'input.trace')
        assert cross['status']=='VERIFY_FAILED'
        doc['guests'][name+'-M']['wrong_request']=cross
        for tool in ['A']+(['S'] if 'mask' in b['structure'] else []):
            key=name+'-'+tool
            d=root/key;original=root/(key+'0')
            ra,rb=[read(v/'receipt.json') for v in [d,original]]
            assert ra['trace']==rb['trace'] and ra['argv']==rb['argv'] and ra['env']==rb['env']
            r=judge(d,b)
            assert r['delivery']=='LEGAL' and r['train_errors']==0
            pair=dict(observer=key,original=key+'0',decision=r)
            prints=[]
            for case in [d,original]:
                out=(case/'stdout').read_text().splitlines()
                if tool=='A':
                    row,=[x for x in csv.reader(out) if x and x[0]=='/in/job.trace']
                    calls=[s for s in (case/'out/exec').read_text().splitlines() if 'execve(' in s and 'open-wbo' in s and s.endswith(' = 0')]
                    assert calls
                    pair[case.name+'_exec']=calls
                    prints.append(row[-1])
                else:
                    assert 'SAT' in out
                    line,=[x for x in out if x.startswith('Complete LTL formula: ')]
                    prints.append(line)
            assert prints[0]==prints[1]
            doc['observer'].append(pair|dict(printed=prints))
    save('protocol/observation-probes.json',doc)
    print('G5',len(plan),'synthetic calls,',len(doc['observer']),'observer pairs, verified backend + certificate controls')
if __name__=='__main__':checks(sys.argv[1])
