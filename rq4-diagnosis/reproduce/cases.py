from models import *
P=Path(__file__).resolve().parents[1]/'protocol'
out=Path('probes')
out.mkdir(exist_ok=True)
calls=[]
def case(name,ma,tools,s=None,sketch=None):
    for a in tools.split():
        txt=s if a.startswith('S') else ma
        f=sha(txt.encode())[:16]+'.trace'
        (out/f).write_text(txt)
        calls.append(dict(id=name,tool=a,sha256=sha(txt.encode()),file=f,sketch=sketch if a.startswith('S') else None))
s=P/'example/input'
case('smoke-A',(s/'A.trace').read_text(),'M A0 A S0 S',(s/'S.trace').read_text(),(s/'S.sketch').read_text().strip())
case('smoke-B',(s/'B.trace').read_text(),'M A')
for x in ('P1','P2'):
    base=(P/'probes'/(x+'.trace')).read_text()
    case(x,base,'A0 A M')
    name=base.replace('G0','G8').replace('And0','And3').replace('F0','F5')
    case(x+'-rename',name,'A M')
    lines=base.splitlines()
    sigs=[l for l in lines if l.startswith('one sig')]
    case(x+'-reverse',base.replace('\n'.join(sigs),'\n'.join(sigs[::-1])),'A M')
b=(P/'probes/P2.trace').read_text()
case('fixed-ok',b.replace('And0.r in (F0 + x0)','And0.r = F0'),'M A')
case('fixed-bad',b.replace('And0.r in (F0 + x0)','And0.r = F0\n    G0.l = F0'),'M A')
case('repeat',b.split('one sig')[0].replace('[3]','[15]')+'fact { root in G\n root.l in G\n root.l.l in And\n root.l.l.l = x0 }\n','M A S',b.split('G,F,')[0]+'---\na','G(G(&(a,?1)))')
(out/'calls.json').write_text(json.dumps(dict(probe=True,calls=calls),indent=1))
print(len(calls))
