"""Compare every word to an isolated reference checkout and to the dual interpreter."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys,json,os,subprocess,itertools,time
from release import blocks,frontend,domain,search


def fixtures():
    for tag,ops,w,pos,neg in [
        ("ring-3","F,G",3,"1::0","0::0"),
        ("ring-4","F,G",4,"1::0","0::0"),
        ("fgneg-4","F,G,!",4,"1;0;1;1::2","0;0;0;1::2"),
        ("x-short","X,F,G",3,"1;0::0","0;1::0"),
        ("x-long","X,F,G",3,"1;0;0;0;0;0;0;0;0::0","0::0")]:
        text=f"{pos}\n---\n{neg}\n---\n{ops}\n---\n[{w}]\n---\n\n---\nfact {{ #DAGNode = {w+1} }}\n"
        p=frontend.compile_bytes(json.dumps(dict(schema=1,B=w+1,trace=tag+".trace")).encode(),text.encode())
        yield tag,p,domain.allocate(p,w+1),str(w)


def baseline():
    for tag,p,a,w in fixtures():
        plan=blocks.analyze(p,a,search.config(search="guided",blockWidth=w))
        print(json.dumps(blocks.catalog(p,plan)))


class End(Exception):pass


def compare(base):
    from release import rectangles
    from audit5.model import same,directory
    env=dict(os.environ,PYTHONPATH=str(base/"method"))
    records=subprocess.check_output([sys.executable,"-B",str(Path(__file__).resolve()),"--base"],
                                    cwd=base,env=env).splitlines()
    assert len(records)==5
    for (tag,p,a,w),old in zip(fixtures(),records):
        for g,h in itertools.product(["on","off"],repeat=2):
            opts=search.config(search="guided",materialization="progressive",blockWidth=w,
                               firstQuotient=g,sampleQuotient=h)
            plan=blocks.analyze(p,a,opts)
            with TemporaryDirectory() as tmp:
                folder=Path(tmp)
                search.dump(folder/"observation-plan.json",plan)
                run=search.Run(folder,opts,float("inf"),None)
                run.p,run.a,run.plan,run.cached,run.b=p,a,plan,None,0
                run.current=run.sd=folder
                def probe(i):
                    run.physical=rectangles.Layout.create(p,a,plan,i,i,0)
                    # Stop immediately after the actual cold/warm lookup.
                    with patch.object(blocks,"action",wraps=blocks.action) as x, \
                         patch.object(blocks,"profile_action",wraps=blocks.profile_action) as y, \
                         patch.object(search,"construct",side_effect=End):
                        try:run.decide("FEASIBLE")
                        except End:pass
                        else:raise AssertionError
                        keys=[repr(c) for c in x.call_args_list+y.call_args_list]
                        assert len(set(keys))==len(keys)
                        return len(keys)
                cold=probe(1)
                book=run.cached[1]
                count=book["work"]
                warm=probe(2)
                assert cold==count["tables"] and warm==count["duplicates"]==0
                directory(p,a,opts,folder,True)
                if g==h=="on":
                    same({k:v for k,v in book.items() if k!="work"},json.loads(old),"all old word records")
                # Verify both computed universal bits and their order against the dual evaluator.
                from audit5.model import reference_action,reference_types,action
                for row in book["records"]:
                    word=row["word"]
                    if plan["types"]:
                        types=reference_types([(4,2)])
                        assert blocks.profile_action(word,types)==reference_action(word,types)
                    else:
                        assert blocks.action(word,plan["shapes"])==action(word,plan["shapes"])
                print(json.dumps(dict(tag=tag,first=g,sample=h,counts=[book[k] for k in
                     ("raw","globalCount","allEightCount","sampleCount")],cold=cold,warm=warm,**count)))


if __name__=="__main__":
    if sys.argv[1]=="--base":baseline()
    else:compare(Path(sys.argv[1]).resolve())
