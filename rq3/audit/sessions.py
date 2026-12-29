"""Correlate intent, traffic, witnesses and local proof obligations."""
from wire import *
from decisions import floor,price
KINDS=('FEASIBLE','EXTEND','DELTA','LEVEL','CAPPED','REWARD')
COUNTS=('logicalQueries','actualCalls','returnedCalls','completedCalls','verifiedCalls')
def goals_ok(goals,f):
    terms=goals['terms'];levels=goals['levels']
    need([z['priority'] for z in levels]==f['ranks'] and len(terms)==len(levels),'level registration')
    for i,(row,t) in enumerate(zip(levels,terms)):
        last=i==len(terms)-1; bits=t['bits']
        need(t['kind']==('minsome' if last else 'maxsome') and t['nonempty'] and t['direction']==(-1 if last else 1)
            and t['priority']==row['priority'] and row['direction']==('MIN' if last else 'MAX') and
            row['bits']==([-x for x in bits] if last else bits) and row['shift']==(len(bits) if last else 0)
            and row['hi']==(0 if last else min(len(bits),t['limit'])),'goal direction or bits')
        if last:need(t['origin']==['default'] and t['expr']=='l+r','default')
        else:need(t['origin'][0]=='source','reward')
def queries(proof,sid,plans,history,messages,models,step,output,record):
    log={x['seq']:x for x in messages}; seen=[];count=Counter()
    ref={};by={k:[0]*5 for k in KINDS}
    need(len(history)<=len(plans) and (not record or len(plans)==len(history)),'logical coverage')
    for i,pl in enumerate(plans):
        q=pl['query'];k=q['kind'];b=q['layer'] or {};effective=b.get('base',k);seq=pl['seq']
        op=log.get(seq)
        if pl['gates']:
            if op:
                need(op['op']=='APPEND' and op['top']-op['first']+1==pl['gates'] and pl['atNs']<=op['begin']['atNs'],'growth plan')
                seen.append(seq)
            seq+=1
        a=log.get(seq) if pl['action']=='ASK' else None
        if a:
            need(a['op']=='ASK' and pl['atNs']<=a['begin']['atNs'] and a['begin']['payload'].split()[0]==pl['hash'],'ASK plan')
            seen.append(seq)
        h=history[i] if i<len(history) else None
        sent=bool(a and a['sent']);back=bool(a and a['response']);done=bool(back and a['status'] in ('SAT','UNSAT'))
        verified=bool(done and h)
        flags=[1,int(sent),int(back),int(done),int(verified)]
        for j,x in enumerate(flags):by[k][j]+=x;count[COUNTS[j]]+=x
        assumptions=h['assumptions'] if h else list(map(int,a['begin']['payload'].split()[1:])) if a else None
        if h:
            need(h['action']==pl['action'] and h['query']==q and h['reference']==ref.get(pl['hash']) and
                 h['status']==('SAT' if h['candidate'] else 'UNSAT'),'query outcome')
            prev=log[seq-1]
            need(h['cursor']==prev['cursor'] and h['chain']==prev['chain_after'] and
                 all(0<abs(x)<=h['cursor'] for x in assumptions),'logical cursor')
            action='LOAD_CONFLICT' if messages[0]['status']=='LOAD_CONFLICT' else 'FALSE' if -1 in assumptions else 'REUSE' if h['reference'] else 'ASK'
            need(action==h['action'] and h['checkedNs']>=pl['atNs'] and h['verifyNs']>=0,'decision source')
            if action=='ASK':
                need(verified and a['call']==h['call'] and a['status']==h['status'] and a['response']['atNs']<=h['checkedNs']
                     and a['begin']['payload']==' '.join([pl['hash'],*map(str,assumptions)]),'decision wire')
                count['assumptions']+=len(assumptions)
            else:
                need(h['call'] is None and not a,'synthetic call')
                if action=='REUSE':
                    prevq=history[h['reference']-1]
                    need(prevq['query']==q and prevq['candidate']==h['candidate'] and prevq['assumptions']==assumptions,'reuse origin')
                    count['reusedProofs']+=1
                else:
                    need(h['status']=='UNSAT','static positive');count['staticDischarges']+=1
            if h['candidate']:
                v=h['candidate'];call=v['fromCall']
                need(call in models and (not a or call==a['call']) and models[call][0]==v['witness'],'projection or fromCall')
                for key,y in models[call][1].items():need(v['values'][key]==y,'graph '+key)
            ref.setdefault(pl['hash'],i+1)
        h0=q['after']+1 if q['after'] is not None else 0
        used=floor(proof.f,pl['k'],h0);static=floor(proof.f,proof.k0,h0)
        dynamic=baseline=None
        if b:
            dynamic=price(proof.f,b['t'],max(proof.f['M'],pl['k']+1,h0))[0]
            baseline=price(proof.f,b['t'],max(proof.f['M'],proof.k0+1,h0))[0]
        row=dict(slot_id=step['slot_id'],task_id=step['task_id'],arm=step['arm'],session=sid,step=step['step'],logical=i+1,
                 plan_seq=pl['seq'],ask_seq=a['seq'] if a else None,kind=k,effective_base=effective,layer_base=b.get('base'),
                 after=q['after'],incumbent=q['incumbent'],locks=q['locks'],threshold=q['threshold'],m=q['m'],mu=b.get('mu'),
                 reward=b.get('t'),cap=b.get('cap'),k=pl['k'],k0=proof.k0,action=pl['action'],assumptions=assumptions,
                 call=a['call'] if sent else None,sent=sent,response=a['status'] if a else None,returned=back,completed=done,
                 verified=verified,logical_status=h['status'] if h else None,reference=h['reference'] if h else None,
                 checkedNs=h['checkedNs'] if h else None,query_hash=pl['hash'],floor=used,static_floor=static,price=dynamic,static_price=baseline,
                 tighter=used>static or (dynamic is not None and dynamic>baseline),
                 evidence=step['evidence']+('/queries.jsonl#'+str(i+1) if h else '/../../intent.jsonl#'+pl['hash']))
        output.append(row)
    need(seen==[x['seq'] for x in messages if x['op'] in ('APPEND','ASK')],'orphan operation')
    if record:
        need(by==record['byKind'] and record['calls']==count['actualCalls'],'byKind')
        for k in (*COUNTS,'staticDischarges','reusedProofs','assumptions'):need(record['stats'][k]==count[k],'counters '+k)
        need(len(set(count[k] for k in COUNTS[1:]))==1,'pending in closed prefix')
    return {**{k:count[k] for k in COUNTS},**{'ask_'+k:by[k][1] for k in KINDS},
            'logical_by_kind':{k:v[0] for k,v in by.items()},'byKind':by}

def prefix(proof,step,raw,msg,plans,model_check,parsed,qr,rec,links):
    num=step['step'];m=step['m'];f=proof.f
    folder=f'step-{num}-{m}/'
    def load(k):
        data=raw.get(folder+k+'.json')
        if not data or not data.endswith(b'\n'):return None
        return json.loads(data)
    info=load('manifest'); goals=load('goals'); record=load('result')
    history=jsonl(raw.get(folder+'queries.jsonl',b''),bool(record))
    step.update(session=None,constructed=bool(goals or info),loaded=False,closed=bool(record),ended=False,
                kBefore=proof.k if proof.full else proof.k0,kAfter=None)
    if rec:need(record==rec,'step result copy')
    if goals:goals_ok(goals,f)
    if not info:
        need(not record and not msg and not plans and not history,'missing manifest')
        return
    sid=info['sessionId'];layout=info['layout'];n=step['n']
    need(info['requestId']==proof.rid and sid==digest({k:x for k,x in info.items() if k!='sessionId'})
         and digest(info['allocation'])==step['allocation_hash'] and layout==dict(step=num,slots=m,w=n+m,
         estimatedPorts=step['ports'],matrixBytes=step['matrixBytes'],semanticB=n+step['C']),'manifest')
    key=digest([info[x] for x in ('allocation','baseHash','descriptor','goals','inputs')]+[layout['w']])
    links['models'][m]=key
    if num==1 and plans:links['first']=plans[0]['query']
    step.update(session=sid,baseHash=info['baseHash'],model=key,actual_w=layout['w'])
    if msg:
        need(msg[0]['op']=='BEGIN' and sum(x['op']=='BEGIN' for x in msg)==1 and
             all(x['op']!='END' for x in msg[:-1]),'session order')
    models,c=check_session(info,goals,msg,raw,parsed,model_check)
    ended=bool(msg and msg[-1]['op']=='END' and msg[-1]['status']=='OK')
    loaded=c['baseLoads']==1
    step.update(loaded=loaded,ended=ended,generatedVars=c['generatedVars'] or None,generatedClauses=c['generatedClauses'] or None,
            baseVars=c['baseVars'] if loaded else None,baseClauses=c['baseClauses'] if loaded else None,
            addedVars=c['addedVars'] if loaded else None,addedClauses=c['addedClauses'] if loaded else None,
            Vars=c['baseVars']+c['addedVars'] if loaded else None,Clauses=c['baseClauses']+c['addedClauses'] if loaded else None)
    step.update(queries(proof,sid,plans,history,msg,models,step,qr,record))
    if record:
        need(ended and loaded and all(x['status'] for x in msg),'step not closed')
        for k in 'baseLoads baseVars addedVars baseClauses addedClauses appendBatches'.split():
            need(record['stats'][k]==c[k],'CNF '+k)
        need(record['stats']['baseBuilds']==record['stats']['solverInstances']==1 and
             record['stats']['loadConflicts']==(msg[0]['status']=='LOAD_CONFLICT'),'session count')
        for k in 'buildNs cnfNs loadNs appendNs solveNs transportNs verifyNs'.split():step[k]=record['stats'][k]
    proof.step(num,m,sid,goals,plans,history,record,msg[-1]['seq'] if msg else None,step)
    if record:
        links['closed'][m]=step['gains']
        links['source'][m]=step['evidence']
