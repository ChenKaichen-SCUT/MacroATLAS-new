"""Finite propositional decision format. Literal 1 is true, -1 false.

The only structure accepted by the serializers is a numbered acyclic circuit
and an ordered manifest of required literals. No raw source text is emitted.
"""



class Circuit:
    def __init__(self,checkpoint=None,gate_limit=None):
        self.checkpoint=checkpoint
        self.gate_limit=gate_limit
        self.ticks=0
        self.defs = [None, ("true", ())]
        self.memo = {}
        self.frozen = False
        self.inputs = {}
        self.facts = []

    def poll(self):
        if self.gate_limit is not None and len(self.defs)-2>self.gate_limit:
            raise MemoryError("configured circuit limit")
        if self.checkpoint is not None:
            self.ticks+=1
            if self.ticks%1024==1: self.checkpoint()

    def variable(self, name):
        self.poll()
        if self.frozen or name in self.inputs:
            raise ValueError(name)
        i = self.inputs[name] = len(self.defs)
        self.defs.append(("var", ()))
        return i

    def gate(self, op, args):
        self.poll()
        key = op, tuple(args)
        if key not in self.memo:
            self.memo[key] = len(self.defs)
            self.defs.append(key)
        return self.memo[key]

    def all(self, xs):
        self.poll()
        vals = set(xs)
        if -1 in vals or any(-x in vals for x in vals):
            return -1
        vals.discard(1)
        if not vals: return 1
        if len(vals)==1: return next(iter(vals))
        return self.gate("and",sorted(vals))

    def any(self, xs):
        return -self.all(-x for x in xs)

    def same(self, a,b):
        if abs(a)==1: return a*b
        if abs(b)==1: return a*b
        if abs(a)==abs(b): return 1 if a==b else -1
        g = self.gate("iff",sorted((abs(a),abs(b))))
        return g if (a<0)==(b<0) else -g

    def select(self, c,a,b):
        if c==1 or a==b: return a
        if c==-1: return b
        return self.any((self.all((c,a)), self.all((-c,b))))

    def add(self, reason, value):
        if self.frozen: raise ValueError('permanent query')
        self.facts.append((reason,value))

    def unique(self, name, bits, present=1):
        bits = list(bits)
        seen = -1
        for i,bit in enumerate(bits):
            self.add(f"{name}/pair/{i}", -self.all((seen,bit)))
            seen = self.any((seen,bit))
        if present is not None:
            self.add(name+"/active", self.same(present,seen))

    def at_least(self,bits,k):
        """Saturating count, with exact removal of constant contributions."""
        bits = list(bits)
        k-=bits.count(1)
        bits = [b for b in bits if abs(b)>1]
        if k<=0: return 1
        if k>len(bits): return -1
        if k>len(bits)//2+1:
            return -self.at_least([-x for x in bits],len(bits)+1-k)
        if k==1: return self.any(bits)
        q = [1]+[-1]*k
        for i,x in enumerate(bits):
            for j in range(min(k,i+1),0,-1):
                q[j]=self.any((q[j],self.all((x,q[j-1]))))
        return q[-1]

    def count4(self,bits):
        """Low four bits, least significant first."""
        v = [-1]*4
        for x in bits:
            for i in range(4):
                if x==-1:
                    break
                v[i], x = -self.same(v[i],x), self.all((x,v[i]))
        return v

    def compare(self,a,b,rel):
        a = a[:3]+[-a[3]]
        b = b[:3]+[-b[3]]
        less, eq = -1,1
        for x,y in zip(a,b):
            z = self.same(x,y)
            less = self.any((self.all((-x,y)),self.all((z,less))))
            eq = self.all((eq,z))
        return {"<":less,">=":-less,">":-self.any((less,eq)),
                "<=":self.any((less,eq)),"=":eq,"!=":-eq}[rel]

    def evaluate(self,true):
        active = set(true)
        if not active<=set(self.inputs.values()):
            raise ValueError("undeclared bit")
        values = [False,True]
        def bit(x):
            return values[abs(x)] == (x>0)
        for i,(op,args) in enumerate(self.defs[2:],2):
            self.poll()
            if op=="var": value=i in active
            elif op=="and": value=all(map(bit,args))
            elif op=="iff": value=bit(args[0])==bit(args[1])
            else: raise ValueError(op)
            values.append(value)
        for origin,value in self.facts:
            if not bit(value):
                raise ValueError(("unsatisfied decision",origin))
        return bit

    def clauses(self,start):
        for v in range(start,len(self.defs)):
            self.poll()
            op,args=self.defs[v]
            if op=="true" and v==1: yield [1]
            elif op=="var" and start==1: continue
            elif op=="and":
                for x in args: yield [-v,x]
                yield [v,*(-x for x in args)]
            elif op=="iff":
                a,b=args
                yield [-v,-a,b]
                yield [-v,a,-b]
                yield [v,a,b]
                yield [v,-a,-b]
            else: raise ValueError("unexpected definition")
        if start==1:
            for _,lit in self.facts: yield [lit]

    def cnf(self,start):
        self.frozen=True
        out=bytearray()
        if start==1:
            out.extend((" ".join(map(str,self.inputs.values()))+"\n").encode())
        n=0
        for n,row in enumerate(self.clauses(start),1):
            out.extend((" ".join(map(str,row))+" 0\n").encode())
        return bytes(out),n

    def descriptor(self):
        return dict(inputs=self.inputs,definitions=self.defs,assertions=self.facts)
