"""One synthetic parser-size control, never part of the measured samples."""
from shared import *
def prepare():
    def trace(i,y):
        vs=[]
        for t in range(228):
            x=(0 if y else 5) if t==i+2 else (1+(t+i)%5 if t%2==0 else -1)
            vs.append(''.join('1' if a==x else '0' for a in range(6)))
        return [y,2*i,vs]
    traces=[trace(i,y) for y in (True,False) for i in range(16)]
    assert all(val(('F','x0'),word_events(v),j)==y for y,j,v in traces)
    f=Path('diagnostic/large.trace')
    f.parent.mkdir()
    f.write_text(text_for(traces)+SYMS+'\n---\n[15]\n---\n---\nfact { root in F\n root.l = x0 }\n')
    assert readback(f)[0]==traces
    save('diagnostic/calls.json',dict(probe=True,calls=[dict(id='synthetic',tool=a,file=f.name,sha256=fhash(f),sketch=None) for a in ('A0','A')]))
def read():
    folder=Path('vm/diagnostic/runs')
    test={}
    for a in ['A0','A']:
        d=folder/('synthetic-'+a)
        r=rawcheck(d)
        assert r['sha256']==fhash('diagnostic/large.trace')
        output=(d/'stdout').read_text()
        test[a]=dict(input=r['sha256'],stack_overflow='java.lang.StackOverflowError' in output,
                     native_binary_execs=sum('execve(' in l and 'open-wbo' in l for l in (d/'out/exec').read_text().splitlines()),
                     graph=(d/'out/graph.json').exists(),exit_code=r['exit_code'],deadline=r['deadline'],
                     receipt_sha256=fhash(d/'receipt.json'))
    print(test)
    save('out/protocol/diagnostic.json',dict(scored=False,n=6,H=228,rows=32,tests=test))
if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare()
    elif sys.argv[1]=='read':read()
