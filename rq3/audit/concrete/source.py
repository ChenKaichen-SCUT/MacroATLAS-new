"""Standalone parser for the syntax consumed in the frozen input inventory."""
from hashlib import sha256
from collections import Counter
import re

LABEL=dict(zip(['!','X','F','G','&','|','->','U'],['Neg','X','F','G','And','Or','Imply','Until']))
ARITY={a:1+(i>=4) for i,a in enumerate(LABEL.values())}
def require(cond,why):
    if not cond: raise ValueError(str(why))

class Reader:
    precedence={'or':1,'and':2,'in':3,'=':3,'+':4,'-':4,'&':5,'->':6,'.':7}
    def __init__(self,text,base):
        self.loc={}; self.source=[]; self.seq=[]; self.idx=0
        pat=re.compile(r'//[^\n]*|\s+|->|\w+|[.\[\]()*~^&:|{},=+-]')
        p=0
        while p<len(text):
            m=pat.match(text,p)
            require(m,("bad token",base+p,text[p:p+50]))
            x=m[0]; p=m.end()
            if x.isspace(): continue
            span=[base+m.start(),base+p,x]
            if x.startswith('//'): span.append('comment')
            else: self.seq.append(span)
            self.source.append(span)
        self.seq.append([base+p,base+p,'<EOF>'])
    def key(self): return self.seq[self.idx][2]
    def take(self,x=None,kind='symbol'):
        t=self.seq[self.idx]
        require(x is None or self.key()==x,(t,x))
        self.idx+=1; t.append(kind if x is None else x)
        return t[2]
    def mark(self,start,x):
        self.loc[id(x)]=[start,self.seq[self.idx-1][1]]
        return x
    def expr(self,lowest=0):
        at=self.seq[self.idx][0]; k=self.key()
        if k=='(':
            self.take('('); node=self.expr(); self.take(')')
        elif k=='all':
            self.take(k); v=self.take(kind='binder'); self.take(':'); pool=self.expr()
            if self.key()=='|':
                self.take('|'); body=self.expr()
            else: body=self.block()
            node=['all',v,pool,body]
        elif k in ['lone','no','~','*','^']:
            self.take(k); node=[k,self.expr(4 if k in ('lone','no') else 8)]
        elif k in ['childrenOf','childrenAndSelfOf','subDAG']:
            self.take(k); self.take('['); node=[k,self.expr()]; self.take(']')
        elif k=='maxsome':
            self.take(k); self.take('['); self.take('2'); self.take(']'); node=[k,2,self.expr(4)]
        else:
            require(re.fullmatch('[A-Za-z][A-Za-z0-9]*',k),self.seq[self.idx])
            node=['ref',self.take(kind='reference')]
        self.mark(at,node)
        while self.precedence.get(self.key(),-1)>=lowest:
            op=self.take(kind='infix')
            rhs=self.expr(self.precedence[op]+(op!='->'))
            node=self.mark(at,[op,node,rhs])
        return node
    def block(self):
        at=self.seq[self.idx][0]; self.take('{'); out=['block']
        while self.key()!='}': out.append(self.expr())
        self.take('}'); require(len(out)>1,'empty fact')
        return self.mark(at,out)
    def program(self):
        names={}; blocks=[]
        while self.key()!='<EOF>':
            if self.key()=='one':
                self.take('one'); self.take('sig'); name=self.take(kind='name')
                self.take('extends'); label=self.take(kind='parent')
                require(name not in names,name); names[name]=label
                self.take('{'); self.take('}')
                if self.key()=='{': blocks.append([name,self.block()])
            else:
                self.take('fact'); blocks.append([None,self.block()])
        self.take('<EOF>'); require(self.idx==len(self.seq),'leftover')
        return names,blocks

def parse(raw):
    text=raw.decode('utf8')
    chunks=[[]]; spans=[]; start=0; rows=[]; n=None; changes=[]; pbase=len(text)
    for no,line in enumerate(text.splitlines(True),1):
        z=line.strip(); part=len(chunks)-1
        if z=='---' and part<5:
            chunks.append([]); kind='delimiter'
            if part==4: pbase=start+len(line)
        else:
            kind=['positive','negative','operators','budget','expected','program'][part]
            if z: chunks[-1].append((no,z))
        spans.append([no,start,start+len(line),kind]); start+=len(line)
    require(4<=len(chunks)<=6,len(chunks))
    for polarity in (True,False):
        for no,z in chunks[int(not polarity)]:
            tr,sep,lp=z.partition('::'); bits=[]
            for idx,step in enumerate(tr.split(';')):
                v=step.split(',')
                if n is None: n=len(v)
                require(set(v)<={'0','1'},no)
                if len(v)!=n: changes.append([no,idx,len(v),n])
                bits.append(''.join(v)[:n].ljust(n,'0'))
            j=int(lp) if sep else 0
            if j==len(bits): changes.append([no,'loop',j,j-1]); j-=1
            require(0<=j<len(bits),no)
            rows.append([no,polarity,j,bits])
    require(n and len(chunks[2])==len(chunks[3])==1,'headers')
    ops=chunks[2][0][1].split(','); alphabet=[LABEL[x] for x in ops if x!='prop']
    depth=chunks[3][0][1]; q=int(depth[1:-1]) if re.fullmatch(r'\[\d+\]',depth) else 2**int(depth)-1
    reader=Reader(text[pbase:],pbase); decl,facts=reader.program()
    bases={}; types={}
    for name in decl:
        v=name; seen=set()
        while decl[v] in decl:
            require(v not in seen,'cycle'); seen.add(v); v=decl[v]
        bases[name]=v; types[v]=decl[v]; require(decl[v] in alphabet,decl[v])
    count=Counter(types.values())
    caps={o:max(count[o],q if len(alphabet)==1 else n+q) for o in alphabet}
    scores=[e for owner,b in facts for e in b[1:] if e[0]=='maxsome']
    require(len(scores)<=1,'scores')
    obj='maxR_minE' if scores else 'minE'
    inventory=dict(sha=sha256(raw).hexdigest(),rows=rows,n=n,ops=ops,depth=depth,q=q,s=n+q,c=len(types),
        C=max(q,len(types)),caps=caps,decl=decl,bases=bases,facts=facts,objective=obj,changes=changes)
    return dict(inv=inventory,loc=reader.loc,lines=spans,tokens=reader.source,
                expected=[s.strip() for _,t in (chunks[4] if len(chunks)>4 else []) for s in t.split(';') if s.strip()],
                program_sha=sha256(text[pbase:].encode()).hexdigest(),program_present=len(chunks)>5)

def formula(s,mapping=None):
    """Parse an ordered prefix term with no algebraic rewriting."""
    s=re.sub(r'\s+','',s); i=0
    def atom():
        nonlocal i
        if i<len(s) and s[i]=='(':
            i+=1; f=atom(); require(s[i:i+1]==')',s); i+=1
            return f
        m=re.match(r'->|[!&|]|\?\d+|[A-Za-z][A-Za-z0-9]*',s[i:])
        require(m,(i,s)); op=m[0]; i+=len(op)
        if mapping is not None: op=mapping.get(op,op)
        args=[]
        if s[i:i+1]=='(':
            i+=1; args.append(atom())
            while s[i:i+1]==',': i+=1; args.append(atom())
            require(s[i:i+1]==')',s); i+=1
        return (LABEL.get(op,op),*args)
    out=atom(); require(i==len(s),s); return out

def identity(inv):
    import json
    return sha256(json.dumps(inv,sort_keys=True,separators=(',',':')).encode()).hexdigest()
