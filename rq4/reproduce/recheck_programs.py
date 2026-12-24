"""Replay the actual C entry point and check Java labels with the supplied sources.
The arithmetic C state relation in models.py remains the coverage test."""
from models import *
import tempfile,shutil
def recheck(m):
    k=Model(m)
    d=Path('audit')/m
    rec=json.loads((d/'coverage.json').read_text())
    src=k.file('*.c')
    sp.run(['gcc','-std=c99','-O0',src,'-o',d/'raw'],check=True)
    seq=rec['mismatch']['prefix'] if rec['mismatch'] else [62,59,74,55]
    path=[]; q=k.start
    for num in seq:
        e=k.go[q,k.ins[k.inputs.index(num)]]
        path.append(e);q=k.edges[e][3]
    expected=[k.edges[e][2][1:] for e in path]
    outs=[k.codes[o] for o in expected]
    c=sp.run([d/'raw'],input=''.join(str(i)+'\n' for i in seq+[-1]),capture_output=True,text=True)
    # -1 exits before another transition is taken.
    assert c.returncode==254
    assert list(map(int,c.stdout.split()))==(outs[:-1] if rec['mismatch'] else outs)
    assert ('Invalid input' in c.stderr)==bool(rec['mismatch'])
    result=dict(input=seq,path=path,expected=outs,events=expected,c_stdout=c.stdout.splitlines(),c_stderr=c.stderr.splitlines())
    cls=m+'_LTL'
    if not (d/(cls+'.java')).exists():shutil.copyfile(k.file('*.java'),d/(cls+'.java'))
    assert k.file('*.java').read_bytes()==(d/(cls+'.java')).read_bytes()
    (d/'Run.java').write_text('''import java.io.*;
class Run {
 public static void main(String[] args) throws Exception {
   var f=new BufferedReader(new InputStreamReader(System.in));
   for(String line;(line=f.readLine())!=null;){
     var eca=new '''+cls+'''();
     for(String symbol:line.split(" ")){
       try{eca.calculateOutput(symbol);}
       catch(IllegalArgumentException ex){System.out.println("REJECT");break;}
     }
     System.out.println("END");
   }
 }
}''')
    sp.run(['javac','-J-Xmx4g','-d',d,d/(cls+'.java'),d/'Run.java'],check=True)
    cases=[path]+[k.access[a]+[e] for e,(a,_,_,_) in enumerate(k.edges) if a in k.access]
    split=len(cases)
    cases.extend(head for _,head,_,_ in k.logs())
    t=sp.run(['java','-cp',d,'Run'],input=''.join(' '.join(k.edges[e][1][1:] for e in p)+'\n' for p in cases),capture_output=True,text=True,check=True)
    actual=t.stdout.split('END\n')[:-1]
    assert len(actual)==len(cases)
    err=[n for n,(p,y) in enumerate(zip(cases,actual)) if y.splitlines()!=[k.edges[e][2][1:] for e in p]]
    result.update(java_first_path=actual[0].splitlines(),java_access=len(cases[1:split]),java_access_failed=sum(0<n<split for n in err),
                  java_logs=len(cases[split:]),java_logs_failed=sum(n>=split for n in err))
    print(m,result,flush=True)
    save(d/'crosscheck.json',result)
for m in ['m217','m34','m85']:recheck(m)
