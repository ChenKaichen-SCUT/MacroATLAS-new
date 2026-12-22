"""Run on passing synthetic transcripts. Reseal after corrupting inner claims."""
from audit5 import certificate, model, source
from criteria import rejects
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil


def mutate(case,request,original,timeout,changes):
    certificate.verify(request,original,timeout_ms=timeout)
    for label,pattern,edit in changes:
        with TemporaryDirectory() as tmp:
            run=Path(tmp)/"attack"
            shutil.copytree(original,run)
            file=next(run.glob(pattern))
            old=file.read_bytes()
            if file.suffix==".cnf":
                values=old.splitlines()
                edit(values)
                file.write_bytes(b"\n".join(values)+b"\n")
            elif file.suffix==".jsonl":
                values=certificate.lines(file)
                edit(values)
                file.write_bytes(b"".join(model.canonical(z)+b"\n" for z in values))
            else:
                values=model.read(file)
                edit(values)
                file.write_bytes(model.canonical(values)+b"\n")
            assert old!=file.read_bytes(),label
            end=model.read(run/"end.json")
            for k,v in [("resultHash","result.json"),("eventsHash","events.jsonl")]:
                end[k]=source.sha((run/v).read_bytes())
            (run/"end.json").write_bytes(model.canonical(end)+b"\n")
            rejects(lambda:certificate.verify(request,run,timeout_ms=timeout))
            print("rejected",case,label)


def proof(k,fn):
    return lambda x:fn(next(v for v in x["bounds"]["facts"] if v["rule"]==k))


def flip(lines):
    i=next(i for i,z in enumerate(lines) if len(z.split())==4 and
           i+3<len(lines) and all(abs(int(v.split()[0]))==abs(int(z.split()[0])) for v in lines[i:i+4]))
    lines[i]=lines[i].lstrip(b"-") if lines[i].startswith(b"-") else b"-"+lines[i]


BOUNDS="bounds.json"
QUERY="step-*/queries.jsonl"
EVENTS="events.jsonl"
CNF="step-1-*/1.cnf"
PATH=[
 ("drop membership",BOUNDS,lambda x:x["bounds"]["facts"].remove(next(z for z in x["bounds"]["facts"] if z["rule"]=="reach"))),
 ("strict",BOUNDS,proof("R01",lambda x:x.update(conclusion=json.loads(json.dumps(x["conclusion"]).replace('"self"','"strict"'))))),
 ("binding",BOUNDS,proof("R06",lambda x:x.update(bindingIds={"-1":"root"}))),
 ("apart",BOUNDS,proof("apart",lambda x:x.update(conclusion=["neq","root","root"]))),
 ("cycle",BOUNDS,proof("exist",lambda x:x.update(premises=[x["id"]]))),
 ("cost",BOUNDS,lambda x:x["bounds"].update(E=5)),
 ("local region",QUERY,lambda x:x[0]["region"].update(h=4)),
 ("double debit",QUERY,lambda x:x[0]["region"].update(edge=8)),
 ("clause deletion",CNF,lambda x:x.pop()),
 ("hidden clause",CNF,lambda x:x.append(b"1 0")),
 ("IFF polarity",CNF,flip),
 ("projection",EVENTS,lambda x:next(z for z in x if z.get("status")=="SAT")["assignment"].append(2)),
 ("session",EVENTS,lambda x:x[0]["header"].__setitem__(1,"0"*64)),
 ("dispatch",EVENTS,lambda x:x.pop(2)),
 ("status", "result.json",lambda x:x["certificate"].update(reason="OPEN")),
 ("m",QUERY,lambda x:x[0]["query"].update(m=0))]


def frame(events,op):
    return next(e["header"] for e in events if e.get("header",[""])[0]==op)


def splice(events,double):
    j=next(i for i,e in enumerate(events) if e.get("header",[""])[0]=="APPEND")
    events[j:j+2]=events[j:j+2]*int(double)*2


def stale(queries):
    old,new=next((u,v) for u,v in zip(queries,queries[1:]) if u["assumptions"] and
                 u["query"]["locks"]!=v["query"]["locks"])
    new["assumptions"].extend(old["assumptions"])
