"""Apply two fixed, independent source edits to a verified R12 runtime. No imports from it."""
from pathlib import Path
import json,hashlib,tarfile,shutil,difflib,subprocess,sys
root=Path(__file__).resolve().parents[1]
dest=root/'trees'
fn='method/release/search.py'
sha=lambda x:hashlib.sha256(x).hexdigest()
def hashes(p):
    return {q.relative_to(p).as_posix():sha(q.read_bytes()) for q in sorted(p.rglob('*')) if q.is_file()}
g0=json.loads((root/'plan/g0.json').read_bytes())
for name,h in json.loads((root/'proof/G1.json').read_bytes())['sha256'].items():
    assert sha((root/'proof'/name).read_bytes())==h
assert not (root.parent/'ledger/raw').exists()
assert not dest.exists()
runtime=Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/'ledger/native.tar'
assert sha(runtime.read_bytes())==g0['env']['ledger/native.tar']
dest.mkdir()
with tarfile.open(runtime) as archive:
    archive.extractall(dest/'FULL',filter='data')
assert hashes(dest/'FULL')==g0['native']
original=(dest/'FULL'/fn).read_bytes()
assert sha(original)=='d10c9d91522653851cb09e0a1b8bdf18ddfa3698db17a3062ec69c14cbd279d4'
lines=original.decode().splitlines(keepends=True)
assert len(lines)==534 and all(s.endswith('\n') and '\r' not in s for s in lines)
def part(i,j):return ''.join(lines[i-1:j])

neutral='''    def neutral_targets(self):
        # P4. Independent syntactic inventory, without any constraint analysis.
        from .relations import operands
        expected={}
        def add(key,priority,kind,direction):
            require(key not in expected,"duplicated objective")
            expected[key]=(priority,kind,direction)
        def visit(node,owner):
            op=node[0]
            if op in frontend.OBJECTIVE:
                add(("source",node[1],owner),node[2],op,1 if op=="maxsome" else -1)
            elif op=="qall":
                visit(node[3],owner)
            elif op in ("and","if","implies"):
                for sub in node[2:] if op=="and" else node[3:]:
                    visit(sub,owner)
        for pos,rank,owner,expr in self.p["facts"]:
            if rank is None: visit(expr,owner)
            else:
                for j,_ in enumerate(operands(expr)): add(("soft",pos,j),rank,"soft",1)
        add(("default",),0,"minsome",-1)
        high=max(x[0] for x in expected.values())
        for i,obj in enumerate(reversed(self.p["objectives"]),1):
            kind=obj["kind"]
            add(("json",i),high+i,kind,-1 if kind.startswith("min") else 1)
        terms=self.program.terms
        require(list(terms)==list(expected),"objective origins")
        for key,row in terms.items():
            require(tuple(row["origin"])==key and (row["priority"],row["kind"],row["direction"])==expected[key],
                    "objective metadata")
        edge=terms[("default",)]
        require([k for k,v in expected.items() if v[0]==0]==[("default",)] and edge["nonempty"]
                and edge["expr"]=="l+r" and tuple(self.program.edge.values())==edge["bits"]
                and any(label=="implicit/nonempty" for label,_ in self.program.c.facts),"default edge objective")
        ranks=sorted({v[0] for v in expected.values()},reverse=True)
        require([row["priority"] for row in self.levels]==ranks,"declaration priorities")
        self.f.update(ranks=ranks,upper=[0 if r==0 else None for r in ranks])
        save(self.path/"target.json",active_bounds.evidence(self.f))

'''
negative='''    def current_negative(self):
        # P2, P4d. Same-session history was reset by begin_prefix.
        last=self.history[-1]
        query=dict(kind="FEASIBLE",m=self.layout["slots"],step=self.layout["step"],
                   locks=[],threshold=None,after=None,incumbent=None,layer=None)
        require(last["status"]=="UNSAT" and last["query"]==query and last["candidate"] is None
                and last["chain"]==self.chain and last["cursor"]==self.high,"current prefix negative")
        source=last
        if last["action"]=="REUSE":
            require(0<last["reference"]<len(self.history),"negative reference")
            source=self.history[last["reference"]-1]
        require(source["status"]=="UNSAT" and source["query"]==query and
                (source["action"]=="ASK" and source["call"] is not None or
                 source["action"]=="FALSE" and -1 in source["assumptions"] or
                 source["action"]=="LOAD_CONFLICT" and self.conflict),"negative basis")
        return dict(request=self.rid,root=self.f["proofIds"][0],parent=self.f["proofIds"][-1],
                    m=self.layout["slots"],session=self.sid,closedAt=self.sequence,
                    decision={k:last[k] for k in ("query","status","action","call","reference",
                             "chain","cursor","assumptions")})

'''
base_init='''            C=self.a["effective"]-p["n"]
            root=digest(data(["rq3-base-v1",self.rid,self.a,C,"nonempty-edge"]))
            self.f=dict(C=C,scope=self.a["request"],operators=bool(p["ops"]),M=0,D=0,E=1,k=-1,
                        impossible=False,retention=dict(enabled=False,reason="rq3-baseline"),proofIds=[root])
            save(self.path/"bounds.json",dict(allocation=self.a,inference="not_used",
                 bounds=dict(root=root,basis="allocation and implicit/nonempty",prior=None)))
        finally: self.phase("inference",start,"inferenceNs")
        self.time_check()
        m=C
        self.prev=self.transfer=None
        self.attained=False
        step=1
'''
a_init='''        from types import MappingProxyType
        static=MappingProxyType(self.f)
        k0=m-1
        while True:
            self.time_check()
            self.f=dict(static,k=k0,proofIds=list(static["proofIds"]))
            self.f.pop("transferred",None)
            best=self.prev=self.transfer=None
            self.attained=False
            step=len(self.r["steps"])+1
'''
decision='''            best=self.lex(seed) if seed is not None else None
            self.exchange("END")
            prior=self.f["k"]
            exclusion=self.current_negative() if best is None else None
'''
cert='''                     certificate=dict(proofIds=run.f["proofIds"],request=run.rid,allocation=run.a,
                         C=run.f["C"],reason=reason,fromCall=best["fromCall"] if best else None,
                         excluded=([0,run.f["C"]] if run.f["impossible"] else
                                   [0,run.f["k"]] if run.f["k"]>=0 else None),
                         session=None if run.f["impossible"] else run.sid,
                         stepHash=digest(data(state["steps"][-1])) if state["steps"] else None,
                         negative=state["steps"][-1]["emptyProof"] if state["steps"] else None,
                         locks=state["steps"][-1]["locks"] if state["steps"] else []))
'''
record=part(473,480).replace('self.prev=dict','step_record=dict').replace('self.prev["m"] if self.prev else None','None').replace('inherited=inherited,inheritNs=cost','inherited=False,inheritNs=0').replace('self.prev)','step_record)')
for arm,protocol in [('BASE','rq3-base-v1'),('A_ONLY','rq3-a-only-v1')]:
    base=arm=='BASE'
    out=part(1,234).replace('prefix-cnf-4-retention',protocol)
    if base:out+='        self.neutral_targets()\n'
    out+=part(235,345)
    if base:out+=neutral
    else:
        out+=part(346,375).replace('self.transfer=None','require(base=="FEASIBLE" and self.prev is None,"independent prefix")\n        self.transfer=None').replace(',self.prev["m"]+1 if self.prev else 0','')
    out+=part(376,411)+negative+part(412,426)
    out+=base_init if base else part(427,435)+a_init
    body=part(440,445)+('            seed=self.decide("FEASIBLE")\n' if base else '            seed=self.first("FEASIBLE")\n')
    body+=decision+part(470,471)
    body+=('            residual=dict(reason="EMPTY",m_eq_C=True,remaining="not_used")\n' if base else part(472,472))
    body+=record
    if base:
        body+='            return best,"EMPTY"\n'
        out+=''.join(s[4:] for s in body.splitlines(keepends=True))
    else:
        out+=body+part(481,483)+'            del seed,best,vector,exclusion,step_record,residual\n'
    out+=part(484,525)+cert+part(528,534)
    compile(out,arm+'/'+fn,'exec')
    patch=root/'variants'/(arm+'.patch')
    patch.write_bytes(''.join(difflib.unified_diff(lines,out.splitlines(keepends=True),'a/'+fn,'b/'+fn)).encode())
    tree=dest/arm
    shutil.copytree(dest/'FULL',tree)
    for flag in (['--check'],[]):
        subprocess.run(['git','-c','core.autocrlf=false','apply','--whitespace=nowarn',*flag,str(patch)],cwd=tree,check=True)
    assert (tree/fn).read_bytes()==out.encode() and hashes(tree)==g0['native']|{fn:sha(out.encode())}
    print(arm,sha(out.encode()),sha(patch.read_bytes()))
assert hashes(dest/'FULL')==g0['native']
