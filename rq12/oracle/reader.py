"""Independent raw input reader. Grammar represents only the measured fragment."""
from hashlib import sha256
import re,json
from lark import Lark,Tree,Token

grammar=r'''
start: declaration*
?declaration: "one" "sig" ID "extends" ID "{" "}" block? -> named
            | "fact" block -> fact
block: "{" clause+ "}"
?clause: "all" ID ":" union body -> forall
       | "maxsome" "[" "2" "]" union -> retention
       | disj
?body: "|" clause | block
?disj: disj "or" conj -> disjunction
     | conj
?conj: conj "and" pred -> conjunction
     | pred
?pred: union "=" union -> equal
     | union "in" union -> subset
     | "lone" union -> unique
     | "no" union -> absent
     | "(" disj ")"
?union: union "+" inter -> plus
      | union "-" inter -> minus
      | inter
?inter: inter "&" prod -> inter
      | prod
?prod: join "->" prod -> cross
     | join
?join: join "." unary -> join
     | unary
?unary: "~" unary -> inverse
      | "*" unary -> star
      | "^" unary -> positive
      | ID "[" union "]" -> function
      | ID -> identifier
      | "(" union ")"
ID: /[a-zA-Z][a-zA-Z0-9]*/
%ignore /\/\/[^\n]*/
%ignore /[ \t\r\n]+/
'''
parser=Lark(grammar,parser='lalr',propagate_positions=True)
names={'forall':'all','disjunction':'or','conjunction':'and','equal':'=','subset':'in',
       'unique':'lone','absent':'no','plus':'+','minus':'-','inter':'&','cross':'->',
       'join':'.','inverse':'~','star':'*','positive':'^','identifier':'ref','block':'block'}
def describe(x):
    if isinstance(x,Token): return str(x)
    args=list(map(describe,x.children))
    if x.data=='retention': return ['maxsome',2,*args]
    if x.data=='function':
        if args[0] not in ('childrenAndSelfOf','childrenOf','subDAG'): raise ValueError(args)
        return args
    return [names[x.data]]+args

def fingerprint(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()

def read(raw):
    fields=[[]]; ranges=[]; pos=0; program=b''; origin=len(raw)
    for number,b in enumerate(raw.splitlines(keepends=True),1):
        end=pos+len(b); value=b.strip(); part=len(fields)-1
        kind=['accept','reject','operators','capacity','ignored','constraint'][part]
        if part<5 and value==b'---':
            fields.append([]); kind='break'
            if part==4: origin=end
        elif part==5: program+=b
        elif part<4 and value: fields[part].append((number,value.decode('ascii')))
        ranges.append([pos,end,number,kind]); pos=end
    if len(fields)<4 or len(fields[2])!=1 or len(fields[3])!=1: raise ValueError('header')
    N=0; sample=[]; edits=[]
    for sign in range(2):
        for number,line in fields[sign]:
            match=re.fullmatch(r'([01,;]+)(?:::(\d+))?',line)
            if not match: raise ValueError(number)
            word=[]
            for i,t in enumerate(match.group(1).split(';')):
                if not re.fullmatch('[01](,[01])*',t): raise ValueError(number)
                bits=t[::2]
                if not N: N=len(bits)
                if len(bits)!=N: edits.append([number,i,len(bits),N])
                word.append((bits+'0'*N)[:N])
            loop=int(match.group(2) or '0')
            if loop>len(word): raise ValueError(number)
            if loop==len(word):
                edits.append([number,'loop',loop,len(word)-1]); loop=len(word)-1
            sample.append([number,sign==0,loop,word])
    opnames={'G':'G','!':'Neg','|':'Or','&':'And','X':'X','F':'F','->':'Imply','U':'Until'}
    ops=fields[2][0][1].split(',')
    labels=[opnames[k] for k in ops if k!='prop']
    literal=fields[3][0][1]
    if literal.isdecimal(): capacity=(1<<int(literal))-1
    elif re.fullmatch(r'\[[0-9]+\]',literal): capacity=int(literal[1:-1])
    else: raise ValueError(literal)
    src=program.decode('ascii'); parsed=parser.parse(src)
    spans=[[origin+t.start_pos,origin+t.end_pos,t.type] for t in parser.lex(src)]
    for x in parsed.iter_subtrees():
        if not x.meta.empty: spans.append([origin+x.meta.start_pos,origin+x.meta.end_pos,str(x.data)])
    decl={}; clauses=[]
    for item in parsed.children:
        if item.data=='named':
            name,parent,*blocks=item.children
            if name in decl: raise ValueError(name)
            decl[str(name)]=str(parent)
            if blocks: clauses.append((str(name),blocks[0]))
        elif item.data=='fact': clauses.append((None,item.children[0]))
        else: raise ValueError(item)
    bases={}
    for a in decl:
        v=a
        for _ in range(len(decl)):
            if decl[v] in labels: break
            v=decl[v]
        else: raise ValueError(a)
        bases[a]=v
    distinct=set(bases.values()); c=len(distinct)
    limits={tag:max(sum(decl[b]==tag for b in distinct),capacity+(N if len(labels)>1 else 0)) for tag in labels}
    ranks=list(parsed.find_data('retention'))
    if len(ranks)>1: raise ValueError('ranking')
    inv=dict(n=N,sha=sha256(raw).hexdigest(),rows=sample,changes=edits,depth=literal,ops=ops,q=capacity,
             s=N+capacity,c=c,C=max(capacity,c),caps=limits,decl=decl,bases=bases,
             facts=[[owner,describe(tree)] for owner,tree in clauses],objective='maxR_minE' if ranks else 'minE')
    return inv,clauses,ranks,ranges+spans

if __name__=='__main__':
    import sys,pathlib
    for d in sorted(pathlib.Path(sys.argv[1]).glob('T*')):
        try:
            inv,_,_,sp=read((d/'original.trace').read_bytes())
            print(json.dumps(dict(task=d.name,inventory=fingerprint(inv),spans=sp),separators=(',',':')))
        except Exception:
            print(d,file=sys.stderr); raise
