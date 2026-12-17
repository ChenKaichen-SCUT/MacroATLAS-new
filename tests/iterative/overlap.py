"""Independent finite placement oracle and one mirrored middle round change."""
from pathlib import Path
import json,sys,shutil
from itertools import product
from audit5 import certificate as c
from audit5.source import Invalid

def model():
    choices=[(start,start+1,d) for start in (0,2,5,8) for d in (1,2,4)]
    seen=0
    for n in range(5):
        for seq in product(choices,repeat=n):
            starts=[range(e-d,u+1) for u,e,d in seq]
            spans=[t[-1]+seq[-1][2]-t[0] if t else 0 for t in product(*starts)
                   if all(t[i]+seq[i][2]<=t[i+1] for i in range(n-1))]
            try:actual=c.schedule(seq)
            except Invalid as ex:
                assert str(ex)=='round overlap' and not spans
            else:assert spans and min(spans)==actual
            seen+=1
    print('independent interval products',seen)

def attack(source,out):
    f=source/'inputs/gap.trace'
    shutil.copytree(source/'guided',out)
    def read(p):return json.loads(p.read_bytes())
    z=read(out/'result.json')
    o=read(out/'command.json')['options']
    def verify():return c.verify(f,out,True,config=o,timeout_ms=120000)['status']
    assert verify()=='OPTIMAL'
    a,m,b=z['scopes'][0]['rounds']
    ev=list(map(json.loads,(out/'events.jsonl').read_text().splitlines()))
    gap=ev[2*(b['firstCall']-1)]['atNs']-ev[2*a['lastCall']-1]['atNs']
    assert m['elapsedNs']<=gap
    # Allow ample global overhead for both tests. Only the inner length changes.
    z['elapsedNs']=max(z['elapsedNs'],gap+1+a['elapsedNs']+b['elapsedNs'])
    def replace(value):
        m['elapsedNs']=value
        (out/'scope-3/round-1/result.json').write_text(json.dumps(m))
        (out/'result.json').write_text(json.dumps(z))
    good=m['elapsedNs']
    replace(good)
    assert verify()=='OPTIMAL'
    replace(gap+1)
    try:result=verify()
    except Invalid as ex:result=str(ex)
    print('honest, gap, mutation, verdict',good,gap,gap+1,result)
    assert result==('OPTIMAL' if '--old' in sys.argv else 'round overlap')
    replace(good)
    assert verify()=='OPTIMAL'

if __name__=='__main__':
    if len(sys.argv)>2:attack(*map(Path,sys.argv[1:3]))
    if '--old' not in sys.argv:model()
