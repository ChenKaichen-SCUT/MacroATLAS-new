"""Serialize the backend's consumed IR and origin intervals. No solver or source verifier imports."""
from hashlib import sha256
import json
import re


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def publish(folder, result):
    a = json.loads((folder/"analysis.json").read_bytes())
    py = result["engine"]=="smt"
    full = (folder/"input.trace").read_bytes()
    part = (full.decode().split("---",5)+[""]*6)[5]
    base = len(full)-len(part.lstrip().encode())
    src = part.strip()
    tokens = [x for x in re.finditer(r"//[^\n]*|--[^\n]*|/\*[\s\S]*?\*/|[a-zA-Z_][a-zA-Z_0-9]*|[0-9]+|&&|->|<=|>=|\S",src)
              if not x[0].startswith(("//","--","/*"))]
    text = [m[0] for m in tokens]
    spans = []
    for t in tokens:
        i,j = t.span()
        spans.append([base+len(src[:i].encode()),base+len(src[:j].encode()),i,j,
                      len(src[:i].encode("utf-16-le"))//2,len(src[:j].encode("utf-16-le"))//2])
    start = {v[2 if py else 4]:i for i,v in enumerate(spans)}
    end = {v[3 if py else 5]:i+1 for i,v in enumerate(spans)}
    forest, obligations, ids = [],[],{}
    dom = {"DAGNode - Literal":"NonLiteral","root.*(l+r)":"RootClosure",
           "childrenAndSelfOf[root.l]":"GlobalBody",
           "childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]":"ResponseHoles"}
    mapper = {"ROOT_LABEL":"root_kind","DIRECT":"direct","ROOT":"root","BELOW":"below","REACH":"reach",
              "DISTINCT":"different","NO_REUSE":"tree","NO_REUSE_OP":"tree_ops","NNF":"nnf","COUNT":"count",
              "PROP":"prop","DISJOINT_AP":"disjoint","left":"lhs","right":"rhs","rightAnd":"rhs_and",
              "maxsome":"old","weakening":"body"}
    B = a["B"]

    def obligation(i,j,kind,b,d,args):
        guard = "ALL"
        raw = value = None
        if kind in ("count","root_kind"):
            guard = {None:"ALWAYS","Literal":"ALWAYS","DAGNode":"ALWAYS","RootClosure":"ALWAYS",
                     "GlobalBody":"LEFT","ResponseHoles":"HOLES","NonLiteral":"NON_LITERAL"}.get(d,"LABEL")
            if kind=="count":
                raw = text[j-1]
                digits = raw.lstrip("0") or "0"
                n = min(int(digits),B+1) if len(digits)<=10 else B+1
                args = [*args[:2],n]
                cmp = args[1]
                if n>B:
                    value = cmp in ("<","<=")
                elif n==0 and cmp in ("<",">="):
                    value = cmp==">="
                elif n==B and cmp in ("<=",">"):
                    value = cmp=="<="
        obligations.append([[i,kind,d,*args],b,guard,raw,value])

    for name,offset in a["declarations"].items():
        i = start[offset]
        linked = name=="G0" and text[i+7:i+8]==["{"]
        j = i+(12 if linked else 7)
        forest.append([i,j,"decl",None,None])
        obligation(i,j,"link" if linked else "declare",None,None,[])

    def visit(node,b=None,d=None):
        i,j = start[node["start"]],end[node["end"]]
        k = node["kind"]
        if k=="signature link":
            return
        parts = node.get("parts",node.get("children",[]))
        if k in ("block","group","and","forall"):
            if k=="forall":
                d = dom.get(node["domain"],node["domain"])
                b = i
                if node["binderId"] in ids or node.get("name",node.get("binder"))!=text[i+1]:
                    raise ValueError("binding collision")
                ids[node["binderId"]] = i
                forest.append([i,j,k,i,d])
            else:
                forest.append([i,j,k,None,None])
            for t in parts:
                visit(t,b,d)
            return
        atom = node.get("atom")
        name = (atom or {}).get("rule") or node.get("fragment") or k
        name = mapper.get(name,name)
        if name=="body":
            for sub in node.get("dependent",parts):
                forest.append([start[sub["start"]],end[sub["end"]],"dependent",b,None])
        if not py and node.get("binderId") is not None and ids.get(node["binderId"])!=b:
            raise ValueError("bound occurrence")
        if py and "bound" in node and ids.get(node["bound"])!=b:
            raise ValueError("bound occurrence")
        forest.append([i,j,"body" if name=="body" else "atom",b,d])
        args = node.get("args",[])
        if atom:
            x,y = atom["a"],atom["b"]
            args = {"below":[y,x],"direct":[x,atom["port"],y],
                    "count":[x,atom["comparison"],atom["limit"]]}.get(name,[x] if x else [])
        obligation(i,j,name,b,d,[] if name=="old" else args)
    for t in a["syntax"]:
        visit(t)
    aliases = {"NOT":"Neg","IMPLIES":"Imply","UNTIL":"Until","AND":"And","OR":"Or"}
    operators = a["operators"] if py else [aliases.get(k,k) for k in a["unary"]+a["binary"]]
    demoted = set(a["declarations"]) & set(a["optional"])
    goals = a["objectives" if py else "goals"]
    identity = dict(request=result["requestSha256"],trace=result["traceSha256"],B=B,AP=a["AP"],
                    operators=sorted(operators),adapter=("RA" if "G0" in demoted else "RR") if demoted else "ordinary",
                    directions=["max" if g["kind"].startswith(("retain-","max-")) else "min" for g in goals],
                    mode={k:result.get(k) for k in ("engine","search","requestedBinaries","sampleQuotient","reuse","stopRule","smtSession")},
                    coordinates=["byteStart","byteEnd","scalarStart","scalarEnd","utf16Start","utf16End"])
    files = {p.relative_to(folder).as_posix():digest(p) for p in folder.glob("round-*/*")
             if p.suffix in (".als",".smt2",".json",".jsonl",".txt")}
    payload = dict(version=1,language="L4",identity=identity,spans=spans,occurrences=sorted(forest),
                   obligations=sorted(obligations,key=lambda row:row[0][0]),derivations=a["derivations"],consumers=a,
                   rounds=result["rounds"],files=files,
                   outcome={k:result.get(k) for k in ("status","certificate","domain","objective","dag","bindings")})
    temp = folder/"source-proof.part"
    temp.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    temp.replace(folder/"source-proof.json")
