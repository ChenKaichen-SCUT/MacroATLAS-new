# Compatible with the upstream Python 3.6 environment. No learning imports in this file.
import json,sys,hashlib
from pathlib import Path
tool=sys.argv[1]; sys.path.insert(0,'/study/'+tool)
if tool=='F':
    from utils.Traces import ExperimentTraces
else:
    from sample import Sample
for d in sorted(Path(sys.argv[2]).glob('T*')):
    t=json.loads((d/'meta.json').read_text())
    if tool not in t['tools']: continue
    p=d/('flie.trace' if tool=='F' else 'sketch.trace')
    assert hashlib.sha256(p.read_bytes()).hexdigest()==t[tool+'_sha']
    if tool=='F':
        a=ExperimentTraces()
        with p.open() as stream: a.readTracesFromStream(stream)
        assert a.operators==t['ops'] and a.depthOfSolution==int(t['depth']) and a.possibleSolution is None
        assert a.numVariables==t['n']
        data=[(s,r.lassoStart,r.traceVector) for s,rs in [(1,a.acceptedTraces),(0,a.rejectedTraces)] for r in rs]
    else:
        a=Sample(positive=[],negative=[],alphabet=[])
        a.readFromFile(str(p))
        assert a.alphabet==[t['to_s'][x] for x in t['aps']]
        assert [t['from_s'][v] for v in a.alphabet]==t['aps'] and a.original_formula in ('',None)
        data=[(s,r.lasso_start,r.vector) for s,rs in [(1,a.positive),(0,a.negative)] for r in rs]
    h=hashlib.sha256()
    for sign,j,word in data:
        h.update(('%d,%d,'%(sign,j)+';'.join(''.join(str(int(x)) for x in bits) for bits in word)+'\n').encode())
    assert len(data)==len(t['shape'])
    print(d.name,len(data),h.hexdigest())
