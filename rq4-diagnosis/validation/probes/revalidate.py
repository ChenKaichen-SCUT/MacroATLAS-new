"""Clean, native replay of closed primary relations without importing the explorer."""
from pathlib import Path
from collections import deque
import json,subprocess as sp,hashlib,gzip,tempfile,re
def read(p):return json.loads(p.read_bytes())
def check_certificate(base):
    name=base.parent.name
    k=Path('r')/base.name/name
    ref=read(base/'metadata.json')
    for f in k.iterdir():
        if f.is_file():assert hashlib.sha256(f.read_bytes()).hexdigest()==ref['hashes'][f.name]
    header,*body=next(k.glob('*.aut')).read_text().splitlines()
    edges=[re.fullmatch(r'\((\d+),"(.+) / (.+)",(\d+)\)',x).groups() for x in body]
    delta={(int(q),x):(i,y,int(r)) for i,(q,x,y,r) in enumerate(edges)}
    assert len(delta)==len(edges)
    target={}
    for lang in ['C','Java']:
        d=base/lang
        status=read(d/'status.json')
        assert not status['divergences'] and not status['frontier'] and not status['missing']
        rel=[json.loads(x) for x in gzip.open(d/'relation.jsonl.gz','rt')]
        assert len(rel)==status['reached']==len({(q,v) for q,v,*_ in rel})
        assert rel[0][0]==int(header.split('(')[1].split(',')[0])
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            if lang=='C':
                src=next(k.glob('*.c'))
                state=','.join(status['variables'])
                # Independent C driver calls the original function, including real stdio.
                text='#define main oldmain\n#include "'+str(src.absolute())+'"\n#undef main\n'
                text+='void dump(void){printf("SNAP'+',%d'*len(status['variables'])+'\\n",'+state+');}\n'
                text+='int main(){int i; dump(); while(scanf("%d",&i)==1){calculate_output(i);dump();}}'
                (td/'test.c').write_text(text)
                sp.run(['gcc','-O1','-std=c99','-fsanitize=undefined','-fno-sanitize-recover=all',td/'test.c','-o',td/'test'],check=True)
                def replay(w):
                    data=' '.join(str(ref['codes'][x]) for x in w)
                    r=sp.run([td/'test'],input=data,text=True,capture_output=True,check=True)
                    lines=r.stdout.splitlines()
                    states=[s[5:] for s in lines if s.startswith('SNAP,')]
                    assert len(states)==len(w)+1
                    if r.stderr:
                        assert r.stderr.strip()=='Invalid input: '+str(ref['codes'][w[-1]])
                        y='REJECT'
                    else:y=next(x for x,v in ref['codes'].items() if str(v)==lines[-2])
                    return states[-2],y,states[-1]
            else:
                src=next(k.glob('*.java'));cls=re.search('public class (\\w+)',src.read_text())[1]
                f=td/(cls+'.java');f.write_bytes(src.read_bytes())
                text='''import java.io.*;
class Verify{
 static String snapshot('''+cls+''' v){return ""+'''+'+","+'.join('v.'+k for k in status['variables'])+''';}
 public static void main(String[] a)throws Exception{
 var input=new BufferedReader(new InputStreamReader(System.in));
 var print=System.out;
 for(String line;(line=input.readLine())!=null;){
    var v=new '''+cls+'''();
    var symbols=line.split(" ");
    System.setOut(new PrintStream(OutputStream.nullOutputStream()));
    for(int i=0;i<symbols.length-1;i++)v.calculateOutput(symbols[i]);
    print.println(snapshot(v));
    System.setOut(print);
    try{v.calculateOutput(symbols[symbols.length-1]);}catch(IllegalArgumentException e){print.println("REJECT");}
    print.println(snapshot(v));
 }
 }
}'''
                (td/'Verify.java').write_text(text)
                sp.run(['javac','-d',td,f,td/'Verify.java'],check=True)
                worker=sp.Popen(['java','-cp',td,'Verify'],stdin=sp.PIPE,stdout=sp.PIPE,text=True)
                def replay(w):
                    worker.stdin.write(' '.join(w)+'\n');worker.stdin.flush()
                    return tuple(worker.stdout.readline().strip() for _ in range(3))
            seen={0};queue=deque([(0,[])]);matched=set();rejects=0
            while queue:
                i,w=queue.popleft()
                q,v,_,rows=rel[i]
                for x,(e,o,j) in zip(ref['inputs'],rows,strict=True):
                    pre,y,post=replay(w+[x])
                    assert pre==v and y==o
                    if (q,x) not in delta:
                        assert e==j==None and y=='REJECT'
                        rejects+=1
                    else:
                        edge,out,next_state=delta[q,x]
                        assert e==edge and y==out and rel[j][:2]==[next_state,post]
                        matched.add(e)
                        if j not in seen:
                            seen.add(j)
                            queue.append((j,w+[x]))
            if lang=='Java':worker.stdin.close();assert not worker.wait()
            assert len(seen)==len(rel) and len(matched)==len(edges)
            target[lang]=dict(states=len(seen),rejects=rejects,checks=len(seen)*len(ref['inputs']),edges=len(matched))
    return target
if __name__=='__main__':
    for d in Path('systems').glob('*/arithmetic'):
        detail=[read(d/lang/'status.json') for lang in ['C','Java']]
        if all(set(x)>={'divergences','frontier'} and not x['divergences'] and not x['frontier'] for x in detail):
            x=check_certificate(d)
            (d/'second.json').write_text(json.dumps(x,indent=2))
            print(d,x)
