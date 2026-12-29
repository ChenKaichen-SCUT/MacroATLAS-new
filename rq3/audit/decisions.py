"""Offline implication checks. Consumes an existing query journal. Does not build any query circuit."""
from wire import digest,need
from collections import Counter,defaultdict
from source import ARITY

def validate_static(arm,rid,bd,f,inv,allochash):
    a=bd['allocation'];b=bd['bounds'];C=inv['C']
    need(digest(a)==allochash and a['effective']==inv['n']+C and a['aliases']==inv['bases']
         and {k:a['signatures'][k]['cap'] for k in inv['caps']}==inv['caps'],'allocation')
    if arm=='BASE':
        root=digest(['rq3-base-v1',rid,a,C,'nonempty-edge'])
        need(b==dict(root=root,basis='allocation and implicit/nonempty',prior=None) and bd['inference']=='not_used','neutral root')
        ranks=[2,0] if inv['objective']=='maxR_minE' else [0]
        neutral=dict(C=C,scope=inv['s'],operators=bool(inv['caps']),M=0,D=0,E=1,k=-1,impossible=False,
                     retention=dict(enabled=False,reason='rq3-baseline'),proofIds=[root],ranks=ranks,upper=[None]*(len(ranks)-1)+[0])
        need(f is None or f==neutral,'neutral registration')
        return neutral
    for j,node in enumerate(b['facts']):
        need(node['id']==j and node['scope']==inv['s'] and node['region']=='global' and
             all(0<=k<j for k in node['premises']),'static ancestry')
        if node['rule']=='R09-R10':
            g=node['witnessClasses']; x=node['conclusion'];z=x['bounds'];rr=x['ranges']
            low={k:max(len(g['/'+k]),rr[k][0]) for k in inv['caps']}
            u=max(len(g['U']),sum(v for k,v in low.items() if ARITY[k]==1))
            D=max(0,len(g['L'])-1,len(g['D']))
            binary=max(D,len(g['B']),sum(v for k,v in low.items() if ARITY[k]==2))
            m=max(1,u+binary,len(g['M']),rr['DAGNode'][0]-inv['n'])
            need((m,u,binary)==(z['M'],z['U'],z['B']) and z['D'] in (D,binary) and
                z['E']==max(m+z['D'],rr['@edge'][0]),'static arithmetic')
        if node['rule']=='meet':
            arms=[b['facts'][j]['conclusion'] for j in node['premises']]
            ok=[z.get('bounds',z) for z in arms if not z.get('bounds',z)['conflict']]
            need(node['conclusion']['conflict']==(not ok) and
                (not ok or all(node['conclusion'][k]==min(x[k] for x in ok) for k in 'LUBDME')),'case arithmetic')
    node=b['facts'][b['root']]['conclusion']
    need(all(b[k]==v for k,v in node.get('bounds',node).items()),'bound root')
    if not f:return None
    need((f['scope'],f['C'],f['proofIds'],f['impossible'])==(inv['s'],C,[b['root']],b['conflict']),'static binding')
    if not b['conflict']:
        need(all(b[k]==f[k] for k in 'MDE') and 1<=f['M']<=C and f['E']>=f['M']+f['D'],'static start')
    ranks=[2,0] if inv['objective']=='maxR_minE' else [0]
    need(f['ranks']==ranks and f['upper'][-1]==0 and
         [x['priority'] for x in f['terms']]==ranks,'priority')
    s=f['retention']
    if s['enabled']:
        pairs=list(map(tuple,s['pairs']));parents=sorted(set(u for u,v in pairs))
        fixed=set(a['aliases'].values()); endpoints=fixed|{f'x{i}' for i in range(inv['n'])}
        need(s['active'] and s['nonempty'] and ranks==[2,0] and s['priority']==2 and s['aliases']==a['aliases']
             and s['parents']==parents and len(parents)==s['p'] and set(sum((list(x) for x in pairs),[]))<=endpoints
             and s['P']==len(pairs)==len(set(pairs)) and s['internal']==len(fixed),'pair set')
        hereditary=(s['root'] in fixed and not s['opaque'] and set(parents)==fixed and
              all(sum(x==u for x,y in pairs)==ARITY[a['types'][u]] for u in fixed))
        need(s['hereditary']==hereditary,'projection structure')
        costs={0:0}
        if not s['truncated']:
            need([r['parent'] for r in s['table']]==parents,'local coverage')
            for r in s['table']:
                next_cost={}
                for j,price in costs.items():
                    for reward,delta in r['options']:
                        k=j+reward
                        next_cost[k]=min(next_cost.get(k,price+delta),price+delta)
                costs=next_cost
        else:costs={}
        need(costs==dict(s['frontier']) and s['upper']==min(s['P'],len(s['possible']),s['capacity'],2*C,max(costs,default=s['P']))
             and s['lower']==max(len(s['required']),1,min(costs,default=0)),'frontier')
    return f

def price(f,t,mu):
    s=f['retention'];d=max(f['D'],min((v for k,v in s['frontier'] if k>=t),default=0))
    z=max(f['E'],mu+d,t+max(0,mu-s['p']))
    return z,min(z-d,z-t+s['p'])
def floor(f,k,h):return max(f['E'],max(f['M'],h,k+1)+f['D'])
def optimistic(f,cost):return f['upper'][:-1]+[f['upper'][-1]-cost]
def excluded(u,v):
    for x,y in zip(u,v,strict=True):
        if x is None:return False
        if x!=y:return x<y
    return True

class Partial(Exception):pass
class Proof:
    def __init__(self,arm,rid,f,inv):
        self.arm=arm;self.rid=rid;self.f=f;self.inv=inv
        self.C=inv['C'];self.full=arm=='FULL';self.base=arm=='BASE'
        self.k0=-1 if self.base or not f or f['impossible'] else f['M']-1
        self.k=self.k0;self.prev=self.best=self.bound=None
        self.ids=list(f['proofIds']) if f else []
        self.transfers=[];self.b07_read=0;self.b07_tight=0
    def ceiling(self,m):
        s=self.f['retention']
        return min(s['upper'],2*m,self.bound if self.bound is not None else s['P'])
    def region(self,h):
        f=self.f;k=self.k;e=floor(f,k,h)
        return dict(edge=e,h=h,k=k,mu=max(f['M'],k+1,h),region='outside' if h else 'global',
                    upper=optimistic(f,e),proofIds=self.ids[:])
    def close(self,m,gain):
        if self.base:return dict(reason='EMPTY',m_eq_C=True,remaining='not_used')
        f=self.f;z=self.region(m+1)
        if f['retention']['enabled']:
            t=self.ceiling(self.C);e=price(f,t,z['mu'])[0]
            z.update(upper=[t,-e],conditional=dict(t=t,minimum=e))
        reason='EMPTY' if m==self.C or not f['operators'] else 'BOUND' if gain is not None and excluded(z['upper'],gain) else 'OPEN'
        return z|dict(reason=reason)

    def step(self,number,m,sid,goals,plans,history,record,seq,out):
        f=self.f;s=f['retention'];prior=self.k
        if not self.full:
            self.k=self.k0;self.prev=self.best=self.bound=None;self.ids=f['proofIds'][:]
        need(m<=self.C and m==(self.C if self.base else self.k0+number),'prefix order')
        old=self.prev;best=self.best
        base='FEASIBLE' if old is None else 'DELTA' if best else 'EXTEND'
        old_m=old['m'] if old else None
        earlier=old['gains'] if best else None
        mu=max(f['M'],self.k+1,old_m+1 if old else 0)
        idx=0;attained=False;transfer=None;locks=[];exclusion=None;inherited=False
        out.update(kBefore=self.k,base=base,incoming_transfer=self.bound,
                   transfer_read=False,transfer_tight=False)
        if self.bound is not None and s['enabled'] and plans:
            out['transfer_read']=True;self.b07_read+=1
            if self.ceiling(m)<min(s['upper'],2*m):
                out['transfer_tight']=True;self.b07_tight+=1
        def take(kind,values=None,t=None,b=None):
            nonlocal idx
            if idx>=len(plans):raise Partial()
            plan=plans[idx]
            eff=b['base'] if b else kind
            after=old_m if eff in ('DELTA','EXTEND') else None
            q=dict(kind=kind,step=number,m=m,locks=list(values or []),threshold=t,layer=b,
                   after=after,incumbent=earlier if eff=='DELTA' else None)
            need(plan['query']==q and plan['k']==self.k and plan['proofIds']==self.ids and plan['session']==sid,
                 f'prefix {number} plan {idx+1} {kind} effective {eff}')
            if idx>=len(history):raise Partial()
            row=history[idx];idx+=1
            region=self.region(after+1 if after is not None else 0)
            if after is not None:region['region']='difference'
            need(row['region']==region and row['query']==q,'recorded region')
            cand=row['candidate']
            if cand:
                g=cand['values']['gains'];M=cand['values']['operatorAll']
                need(self.k<M<=m and (after is None or M>after) and
                     (q['incumbent'] is None or g>q['incumbent']) and
                     g[:len(q['locks'])]==q['locks'] and (t is None or g[len(q['locks'])]>=t),'SAT slice')
                if b:need(g[0]>=b['t'] and (b['cap'] is None or -g[1]<=b['cap']) and M<=b['maxLive'],'local slice')
            return cand
        def layer(t,capped):
            lo,limit=price(f,t,mu)
            return dict(base=base,t=t,mu=mu,minimum=lo,cap=lo if capped else None,
                        maxLive=min(m,limit) if capped else m,full=t==s['P'],equal=capped and lo==t,
                        membership=len(s['pairs']),parents=self.ids[:],upper=self.ceiling(m))
        seed=None
        try:
            if s['enabled']:
                t=self.ceiling(m)
                while t>=s['lower']:
                    cap=layer(t,True);seed=take('CAPPED',b=cap)
                    if not seed:
                        if s['hereditary'] and base!='DELTA' and m>=s['internal'] and cap['full'] and cap['cap']>=s['P']:
                            last=history[idx-1]
                            need(last['status']=='UNSAT' and (base=='FEASIBLE' or old['emptyProof'] and self.k==old_m)
                                 and all(x[1] in ('identity','reach','away','fix','ban','same','different') for x in s['rules']),
                                 'B07 applicability')
                            transfer=dict(step=number,m=m,session=sid,parent=self.ids[-1],P=t,bound=t-1,
                                projectedCost=t,source=idx,query=last['query'],checkedNs=last['checkedNs'],chain=last['chain'])
                            self.bound=t-1;self.ids.append(digest(transfer));self.transfers.append(transfer)
                        else:seed=take('REWARD',b=layer(t,False))
                    if seed:
                        need(seed['values']['gains'][0]==t,'reward optimum');attained=True;break
                    t-=1
            if not seed:seed=take(base)
            out['seed']=bool(seed)
            if seed:
                gains=[];up=optimistic(f,floor(f,self.k,0))
                for i,row in enumerate(goals['levels']):
                    hi=row['hi'] if up[i] is None else min(row['hi'],up[i])
                    if attained:hi=seed['values']['gains'][0] if i==0 else -price(f,gains[0],max(f['M'],self.k+1))[0]
                    lo=seed['values']['gains'][i];initial=hi
                    reason='BOUND_MET' if lo==hi else 'BISECTION'
                    need(lo<=hi,'upper below attainer')
                    while hi>lo:
                        mid=(lo+hi+1)//2
                        got=take('LEVEL',gains,mid)
                        if got:
                            seed=got;lo=got['values']['gains'][i];need(mid<=lo<=hi,'threshold update')
                        else:hi=mid-1
                    locks.append(dict(rank=i,initial=initial,value=lo,reason=reason,proofIds=self.ids[:],attainer=seed['fromCall']))
                    gains.append(lo)
                best=seed
            elif best:
                need(base=='DELTA' and history[idx-1]['status']=='UNSAT' and old['gains']==best['values']['gains'] and
                    old['fromCall']==best['fromCall'] and best['values']['operatorAll']<=old_m<m,'inheritance')
                inherited=True
            else:
                last=history[idx-1]
                need(last['status']=='UNSAT' and last['query']['kind']==base and
                     (base=='FEASIBLE' or self.full and base=='EXTEND' and old_m==prior==m-1),'prefix negative')
                exclusion=dict(request=self.rid,root=self.ids[0],parent=self.ids[-1],m=m,session=sid,closedAt=seq,
                     decision={k:last[k] for k in ('query','status','action','call','reference','chain','cursor','assumptions')})
                if self.full:
                    exclusion['old']=prior;self.k=m;self.ids.append(digest(exclusion))
            need(idx==len(history)==len(plans),'surplus decisions')
        except Partial:
            need(record is None,'closed prefix with missing decision')
            return
        if record is None:return
        vector=best['values']['gains'] if best else None
        residual=self.close(m,vector)
        expected=dict(transfer=transfer,step=number,m=m,kBefore=prior,kAfter=self.k,emptyProof=exclusion,after=old_m,
            gains=vector,fromCall=best['fromCall'] if best else None, inherited=inherited,outside=residual,locks=locks,
            M_lb=f['M'],D_lb=f['D'],E_lb=f['E'],proofIds=self.ids[:],w=self.inv['n']+m,
            s=self.inv['s'],effectiveScope=self.inv['n']+self.C,C=self.C)
        for k,v in expected.items():need(record[k]==v,'step '+str(number)+' '+k)
        need((inherited or record['inheritNs']==0) and (not best or self.k<best['values']['operatorAll']),'step state')
        out.update(kAfter=self.k,gains=vector,M=best['values']['operatorAll'] if best else None,
            E=best['values']['Eall'] if best else None,inherited=inherited,inheritNs=record['inheritNs'],fromCall=record['fromCall'],
            transfer=transfer,upper=residual.get('upper'),reason=residual['reason'])
        self.best=best;self.prev=record

    def root(self,r,a,sid):
        c=r['certificate']; f=self.f; best=self.best
        need(f and c and r['domain']=='COMPLETE@final-scope' and r['uncovered']==[],'coverage')
        if f['impossible']:need(c['reason']=='CONFLICT' and not r['steps'] and not best,'global conflict')
        else:
            need(self.prev and self.prev['outside']['reason']==c['reason'] in ('EMPTY','BOUND'),'open final prefix')
        need((best is not None)==(r['status']=='OPTIMAL') and r['witness']==(best['witness'] if best else None),'attaining graph')
        need(c['proofIds']==self.ids and c['fromCall']==(best['fromCall'] if best else None),'certificate ancestry')
        prior=self.C if f['impossible'] else self.k
        need(c['excluded']==([0,prior] if prior>=0 or self.full else None),'excluded interval')
        if not self.full:
            need(c['request']==self.rid and c['allocation']==a and c['C']==self.C and c['session']==sid and
                 c['stepHash']==(digest(self.prev) if self.prev else None) and c['negative']==(self.prev['emptyProof'] if self.prev else None)
                 and c['locks']==(self.prev['locks'] if self.prev else []),'experimental binding')
        if best:
            for k in ['directions','objective','gains']:need(r[k]==best['values'][k],'final '+k)
        else:need(c['reason']!='BOUND' and r['objective'] is None,'unfounded UNSAT')
