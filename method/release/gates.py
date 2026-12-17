"""Finite propositional decision format. Literal 1 is true, -1 false.

The only structure accepted by the serializers is a numbered acyclic circuit
and an ordered manifest of required literals. No raw source text is emitted.
"""
from collections import Counter


class Circuit:
    def __init__(self,checkpoint=None,gate_limit=None):
        self.checkpoint=checkpoint
        self.gate_limit=gate_limit
        self.ticks=0
        self.defs = [None, ("true", ())]
        self.memo = {}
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
        if name in self.inputs:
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

    def reachable(self):
        used = Counter(abs(x) for _,x in self.facts)
        for i in range(len(self.defs)-1,1,-1):
            if i in used:
                used.update(abs(g) for g in self.defs[i][1])
        return used

    def alloy(self):
        """A singleton carrier, one optional self edge per input or shared gate."""
        used = self.reachable()
        def lit(x):
            return expr[x] if x>0 else "(! "+expr[-x]+")"
        expr = {1:"(some Cell)"}
        declared, req = [], []
        for i,(op,args) in enumerate(self.defs[2:],2):
            self.poll()
            name = f"b{i}"
            if op!="var" and i not in used:
                continue
            if op!="var":
                join = " && " if op=="and" else " <=> "
                text = "("+join.join(map(lit,args))+")"
                if used[i]==1 and len(text)<400:
                    expr[i]=text
                    continue
                req.append(f"((some {name}) <=> {text})")
            declared.append(name)
            expr[i]=f"(some {name})"
        req.extend(lit(x) for _,x in self.facts if x!=1)
        fields = ", ".join(declared)+": set Cell" if declared else ""
        body = "\n".join("  "+line for line in req)
        return f"one sig Cell {{ {fields} }}\nfact {{\n{body}\n}}\nrun {{}} for 1 Cell, 2 Int\n"

    def smt(self):
        used = self.reachable()
        def atom(x):
            if x==1: return "true"
            if x==-1: return "false"
            return f"b{x}" if x>0 else f"(not b{-x})"
        lines = ["(set-logic QF_UF)"]
        for i,(op,args) in enumerate(self.defs[2:],2):
            self.poll()
            if op=="var":
                lines.append(f"(declare-fun b{i} () Bool)")
            elif i in used:
                op = "=" if op=="iff" else "and"
                lines.append(f"(define-fun b{i} () Bool ({op} {' '.join(map(atom,args))}))")
        lines.extend(f"(assert {atom(x)})" for _,x in self.facts if x!=1)
        return "\n".join(lines)+"\n(check-sat)\n"

    def descriptor(self):
        return dict(inputs=self.inputs,definitions=self.defs,assertions=self.facts)
