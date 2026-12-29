"""Verify recorded bytes and existing SAT projections only. Never submit a decision."""
import hashlib,json,io
from collections import Counter,defaultdict
def H(b):return hashlib.sha256(b).hexdigest()
def digest(x):return H(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())
def need(ok,why):
    if not ok:raise ValueError(why)
def jsonl(b,strict=False):
    if strict:need(not b or b.endswith(b'\n'),'truncated journal')
    return [json.loads(x) for x in b.split(b'\n')[:-1]]
def frames(events,intent,rid,raw):
    pending=None; out={}; seq=0; clock=0; issued=0; plans=[]; flush={}
    for x in intent:
        if x['event']=='PLAN':
            need(x['request']==rid and x['hash']==digest(x['query']),'PLAN binding')
            plans.append(x)
        else:
            need(x['event']=='FLUSH' and x['seq'] not in flush,'FLUSH identity')
            flush[x['seq']]=x
    for ev in events:
        need(ev['atNs']>=clock,'event order');clock=ev['atNs']
        if ev['event']=='START':
            seq+=1
            op,r,sid,step,m,i,call,base,chain,first,top,count,hh,ms=ev['header']
            need(pending is None and i==seq and rid==r and op in ('BEGIN','APPEND','ASK','END'),'message order')
            sent=flush.get(i)
            need(0<=ev['startedNs']<=ev['budgetAtNs']<=clock and ev['budgetAtNs']<180000000000
                 and ev['budgetMs']==ms==max(1,(180000000000-ev['budgetAtNs'])//1000000),'internal budget')
            if sent:
                need(sent['op']==op and sent['session']==sid and clock<=sent['atNs'],'sent binding')
            if op=='ASK':
                need(call==issued+1,'call id')
                if sent:issued+=1
                data=ev['payload'].encode()
            elif op=='END':
                need(ev['payload'] is None,'END body')
                data=b''
            else:
                need(ev['payload']==f'step-{step}-{m}/{seq}.cnf','segment file')
                data=raw[ev['payload']]
            need((op=='ASK' or call==0) and hh==H(data),'payload digest')
            reply=H((' '.join(map(str,ev['header']))+' '+str(len(data))).encode('ascii'))
            pending=out[seq]=dict(seq=i,sid=sid,step=step,m=m,op=op,call=call,base=base,chain=chain,first=first,
                        top=top,count=count,hash=hh,reply=reply,sent=sent,begin=ev,response=None,status=None)
        elif ev['event']=='RETURN':
            need(pending and pending['sent'] and pending['reply']==ev['reply'] and
                 pending['sent']['atNs']<=clock and 0<=ev['workNs']<=clock-pending['begin']['atNs'],'RETURN binding')
            status=ev['status']
            need(status in (['SAT','UNSAT','TIMEOUT','UNKNOWN'] if pending['op']=='ASK' else
                 ['OK','LOAD_CONFLICT'] if pending['op']=='BEGIN' else ['OK']),'frame status')
            need((status=='LOAD_CONFLICT')==(ev['index']!=0) and (status=='SAT' or ev['assignment']==[]),'frame data')
            pending.update(response=ev,status=status); pending=None
        else:
            need(pending and ev['event']=='FAILURE','unbound failure')
            pending['failure']=ev; pending=None
    need(set(flush)<=set(out),'unknown FLUSH')
    return out,plans

def segment(data,frm,ids,values,mask):
    """Parse definitional CNF in topological order. Evaluate existing models together as bit masks."""
    first,top=frm['first'],frm['top']
    buf=io.BytesIO(data); clauses=frm['count'];seen=0
    if first==1:
        need(buf.readline()==(' '.join(map(str,ids))+'\n').encode(),'projection ids')
    def row():
        nonlocal seen
        line=buf.readline(); seen+=1
        need(line.endswith(b' 0\n'),'clause delimiter')
        return tuple(map(int,line[:-3].split()))
    def val(lit):
        return values[lit] if lit>0 else mask^values[-lit]
    for v in range(first,top+1):
        if v==1:need(row()==(1,),'true unit');values[1]=mask;continue
        if v in ids:need(first==1,'later input');continue
        a=row()
        need(a[0]==-v and len(a) in (2,3),'gate head')
        if len(a)==3:
            x,y=-a[1],a[2]
            need(0<x<y<v and row()==(-v,x,-y) and row()==(v,x,y) and row()==(v,-x,-y),'iff clauses')
            values[v]=mask^values[x]^values[y]
        else:
            args=[]; z=mask
            while len(a)==2 and a[0]==-v:
                x=a[1];need(0<abs(x)<v and (not args or args[-1]<x),'and input')
                args.append(x);z&=val(x);a=row()
            need(len(args)>=2 and a==(v,*[-x for x in args]),'reverse implication')
            values[v]=z
    start_facts=seen
    if first==1:
        while seen<clauses:
            a=row();need(len(a)==1 and 0<abs(a[0])<=top and val(a[0])==mask,'base unit')
    need(seen==clauses and not buf.read(1),'segment size')
    if frm['status']=='LOAD_CONFLICT':need(start_facts<frm['response']['index']<=clauses,'conflict index')

def model_projection(inputs,assignment,n,aliases):
    true={v for v in assignment if v>0};roots=[];labels={};ports={};names={}
    for label,addr in inputs.items():
        if addr not in true:continue
        kind,*rest=label.split('/')
        if kind=='root':roots.append(int(rest[0]))
        elif kind=='label':
            j=int(rest[0]);need(j not in labels,'double label');labels[j]=rest[1]
        elif kind=='port':
            p=(int(rest[0]),rest[1]);need(p not in ports,'double role');ports[p]=int(rest[2])
        elif kind=='identity':
            need(rest[0] not in names,'nonunique name');names[rest[0]]=int(rest[1])
        else:raise ValueError('input vocabulary')
    need(len(roots)==1 and sorted(labels)==list(range(n,n+len(labels))) and set(names)==set(aliases.values()),'activity')
    need(all(i in labels and 0<=j<i for (i,_),j in ports.items()),'addresses')
    return dict(nodes=[[f'x{i}',[]] for i in range(n)]+[[labels[i],[ports[i,r] for r in 'lr' if (i,r) in ports]]
                for i in sorted(labels)],root=roots[0],names={k:names[v] for k,v in aliases.items()})

def check_session(info,goals,messages,raw,parsed,graph_check):
    ids=dict.fromkeys(sorted(info['inputs'].values()))
    need(len(ids)==len(info['inputs']) and info['goals']==digest(goals),'goals and variables')
    sat={x['call']:x['response']['assignment'] for x in messages if x['status']=='SAT'}
    mask=(1<<len(sat))-1; columns={};bits=[0]*(max((x['top'] for x in messages),default=0)+1)
    for j,(call,ass) in enumerate(sat.items()):
        need([abs(v) for v in ass]==list(ids),'SAT coverage')
        for v in ass:
            if v>0:bits[v]|=1<<j
        columns[call]=j
    high=0; chain=info['baseHash'];c=Counter(); candidates={}
    for frm in messages:
        op=frm['op'];status=frm['status']; top=frm['top']; start=frm['begin']
        need(frm['sid']==info['sessionId'] and frm['m']==info['layout']['slots'] and frm['step']==info['layout']['step']
             and frm['base']==info['baseHash'] and frm['chain']==chain,'session header')
        if op in ('BEGIN','APPEND'):
            need(frm['first']==high+1<=top and ((op=='BEGIN')==(high==0)) and
                 (op!='BEGIN' or frm['hash']==chain),'segment cursor')
            segment(raw[start['payload']],frm,ids,bits,mask)
            c['generatedClauses']+=frm['count'];c['generatedVars']+=top-high
            if status:
                c['baseClauses' if op=='BEGIN' else 'addedClauses']+=frm['count']
                c['baseVars' if op=='BEGIN' else 'addedVars']+=top-high
                c['baseLoads' if op=='BEGIN' else 'appendBatches']+=1
                if op=='APPEND':chain=H((chain+frm['hash']).encode())
                high=top
        else:
            need(frm['first']==frm['count']==0 and top==high>0,'non-growing cursor')
            if op=='ASK' and status=='SAT':
                call=frm['call']; g=model_projection(info['inputs'],sat[call],parsed['inv']['n'],parsed['inv']['bases'])
                v=graph_check(g)
                def test(lit):
                    need(0<abs(lit)<=top,'literal outside cursor')
                    return bool(bits[abs(lit)] & (1<<columns[call]))==(lit>0)
                need(all(test(int(x)) for x in start['payload'].split()[1:]),'assumption false in SAT')
                gain=[sum(map(test,t['bits']))-t['shift'] for t in goals['levels']]
                need(gain==v['gains'],'SAT goal bits')
                candidates[call]=(g,v)
        frm.update(cursor=high,chain_after=chain)
    return candidates,c

def clock_check(r,frames):
    last=0; keys={'read':'readNs','inference':'inferenceNs','build':'buildNs','base':'cnfNs','plan':'cnfNs',
                 'verify':'verifyNs','inherit':'verifyNs','cleanup':'cleanupNs'}
    sums=Counter(); per=defaultdict(Counter); timeline=set()
    for t in r['timeline']:
        name=t['phase'];i=t['step'];seq=t['messageSeq'];dt=t['endNs']-t['beginNs']
        need(last<=t['beginNs']<=t['endNs']<=r['elapsedNs'],'timeline order')
        last=t['endNs']
        if seq is None:
            k=keys[name]; sums[k]+=dt; per[i][k]+=dt
            if name=='inherit':per[i]['inheritNs']+=dt
        else:
            a=frames[seq]
            need(a['op']==name and i==a['step'] and a['begin']['startedNs']==t['beginNs'] and
                 a['response']['atNs']==last and seq not in timeline,'message timeline')
            timeline.add(seq)
            work=a['response']['workNs'];k=dict(BEGIN='loadNs',APPEND='appendNs',ASK='solveNs',END='transportNs')[name]
            for target in (sums,per[i]):
                target[k]+=work;target['transportNs']+=dt-work
    need(timeline=={k for k,v in frames.items() if v['response']},'missing timeline')
    for k in 'readNs inferenceNs buildNs cnfNs loadNs appendNs solveNs transportNs verifyNs cleanupNs'.split():
        need(sums[k]==r[k],k)
    for rec in r['steps']:
        for k,z in per[rec['step']].items():need(z==(rec[k] if k=='inheritNs' else rec['stats'][k]),'step clock '+k)
    if r['status'] in ('OPTIMAL','UNSAT'):need(r['proofNs']==r['elapsedNs']<180000000000,'late proof')
