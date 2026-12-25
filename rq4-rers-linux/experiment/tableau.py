"""Independent LTL emptiness over unrestricted Boolean words. No Spot or BDD.
A state is a conjunction of obligations before the next valuation. Expansion
chooses branches and imposes consistent signed atoms on this valuation.
Until may defer only with its LHS true. Release may defer only with RHS true.
Every Until must be discharged or absent infinitely often. A reachable cyclic
SCC containing an internal non-deferring edge per Until suffices: concatenate
connecting paths in the SCC and repeat. Conversely any accepting run eventually
stays in such a component. Finite closure gives termination.
"""
from collections import deque
from functools import lru_cache
def norm(a,neg=False):
    if isinstance(a,str):return ('-' if neg else '+',a)
    k=a[0];x=a[1]
    if k=='!':return norm(x,not neg)
    if k=='->':return norm(('|',('!',x),a[2]),neg)
    if k=='X':return (k,norm(x,neg))
    if k in ('G','F'):
        f=(k=='F')!=neg
        return ('U' if f else 'V',('1' if f else '0',),norm(x,neg))
    dual={'U':'V','V':'U','|':'&','&':'|'}
    return (dual[k] if neg else k,norm(x,neg),norm(a[2],neg))
def nonempty(a):
    states=[frozenset([norm(a)])];number={states[0]:0};adj=[];rev=[set()];strong=set()
    for v,ob in enumerate(states):
        queue=[(ob,frozenset(),frozenset(),frozenset())];out=set()
        while queue:
            pending,past,nxt,defer=queue.pop()
            if not pending:
                if nxt not in number:
                    number[nxt]=len(states);states.append(nxt);rev.append(set())
                t=number[nxt];out.add((t,defer));rev[t].add(v);continue
            f=min(pending,key=str);op=f[0];rest=pending-{f};past=past|{f}
            def branch(*more,after=None,delayed=False):
                queue.append(((rest|set(more))-past,past,nxt if after is None else nxt|{after},defer|{f} if delayed else defer))
            if op=='0':continue
            if op=='1':branch()
            elif op in ('+','-'):
                if (('+' if op=='-' else '-'),f[1]) not in past:branch()
            elif op=='X':branch(after=f[1])
            elif op=='&':branch(*f[1:])
            elif op=='|':branch(f[1]);branch(f[2])
            elif op=='U':strong.add(f);branch(f[2]);branch(f[1],after=f,delayed=True)
            else:
                assert op=='V'
                branch(*f[1:]);branch(f[2],after=f)
        adj.append(out)
    def reach(v,fn):
        seen={v};q=[v]
        for z in q:
            for x in fn(z):
                if x not in seen:seen.add(x);q.append(x)
        return seen
    left=set(range(len(states)))
    while left:
        v=min(left)
        comp=reach(v,lambda z:(x for x,d in adj[z]))&reach(v,lambda z:rev[z])
        left-=comp
        edges=[d for x in comp for y,d in adj[x] if y in comp]
        if edges and not set(strong).intersection(*edges):return True
    return False
