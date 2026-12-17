"""Diagnostic cross-product and hand-derived separating grammar controls."""
from release.frontend import compile_bytes,Rejected
from audit5.source import read_bytes,Invalid,Outside
import itertools as I
from collections import Counter
import sys,json
a=b'{"schema":1,"B":2,"trace":"p"}'
def parse(f,t):
    try:return f(a,t)['facts']
    except Outside:return 'UNSUPPORTED'
    except Rejected as e:return e.status
    except Invalid:return 'INVALID_INPUT'
diff=[]
counts=Counter()
def read(expr):
    t=f'1---0---F,G---[1]------fact {{ {expr} }}'.encode()
    return tuple(parse(f,t) for f in (compile_bytes,read_bytes))
for l,op,r in I.product(['true','some F','not some F','F','F.l','univ','1','all x:set G | true','minsome F'],
                        ['=', '!=','in','!in','and','=>','+','->','iff',' '],
                        ['! some G','not G in F','not minsome F','!in F','not some univ','not not G','some F','some univ','univ','all v:set F | true','not (false) some F','not none','not !true','minsome F','foo[univ]','not true => true else false','!all v:F | v in G some G']):
    expr=f'{l} {op} {r}'
    x,y=read(expr)
    if x!=y:diff.append((expr,x,y))
    counts['different' if x!=y else 'tree' if isinstance(x,list) else x]+=1
print(dict(counts))
if '--before' in sys.argv:
    print(json.dumps(diff))
    assert len(diff)==130 and all(isinstance(x,str) and isinstance(y,str) for _,x,y in diff)
else:
    assert not diff,diff[:10]
    for expr in ['F + some univ','true in not some univ','not no !univ','some ^some univ','some #not some univ','F & #univ = F']:
        assert read(expr)==('INVALID_INPUT',)*2,expr
    for expr in ['some F => no G','all v:F | v in F and some G','some F = !some G',
                 'true != not all v:F | some G','some F not some G','some F = not G !in F','#F >= 0']:
        x,y=read(expr)
        assert isinstance(x,list) and x==y,expr
    print('separators 6 invalid, 7 valid')
