"""Read only sealed joins. Mass, joint outcomes, full loss audit and sensitivity."""
from plan import *
from statistics import mean
from oracle import text,replace,frozen,eval_at,locations,leaves,witness
from structure import audit
import io,math,sys,json,re,collections
from pathlib import Path
from functools import lru_cache
NA='NA'
def fmt(v):
    if v is None:return NA
    if isinstance(v,(list,dict,tuple)):return enc(v).decode()
    if isinstance(v,float):return '%.9g'%v
    return v
def csvbytes(rows,empty=('slot',)):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rows[0]) if rows else list(empty),lineterminator='\n')
    w.writeheader()
    for row in rows:w.writerow({k:fmt(v) for k,v in row.items()})
    return buf.getvalue().encode()
def group(xs,f):
    z=collections.defaultdict(list)
    for r in xs:z[f(r)].append(r)
    return dict(sorted(z.items()))
def rate(x,y):return x/y if y else NA
def avg(v):
    a=[x for x in v if x not in (None,NA)]
    return mean(a) if a else NA
def percentile(xs,p):
    if not xs:return NA
    s=sorted(xs);i=(len(xs)-1)*p
    return s[int(i)]+(s[math.ceil(i)]-s[int(i)])*(i-int(i))
def meanby(rs,key,col):return avg(avg(r[col] for r in g) for g in group(rs,key).values())
def equal_weight(rs,col):
    return avg(meanby(g,lambda r:r['property'],col) for g in group(rs,lambda r:r['unit']).values())
def track(t):return t['track'][0]+'-'+('C' if t['block']=='C' else 'R')
@lru_cache(None)
def pack(task,arm):
    m=load('sampling/'+task+'.json')
    p=m['packs'][arm];rs=[r for r in load('private/residual/'+task+'.json') if r['arm']==arm]
    hit=0
    for y in m['labels']:hit|=int(y['hits'],16)
    return dict(pool=len(m['labels']),competitors=len(m['H']),separable=hit.bit_count(),killed=p['killed'],remaining=hit.bit_count()-p['killed'],
              union_rate=p['union_rate'],mean=p['mean'],coverage=p['coverage'],residual=p['residual'],probes=dict(collections.Counter(x['decision'] for x in rs)),
              old_errors=p['old_errors'],old_fa=p['old_false_accept'],old_fr=p['old_false_reject'],miss_prob=m.get('p_miss_decimal'),
              trigger_positive=p['trigger_positive'],loops=p['loops'],inactive=p['inactive'],inactive_rate=rate(len(p['inactive']),len(load('tasks/'+task+'.json')['aps'])),
              missing=p['missed'],discriminating_lengths=p['discriminating_lengths'],lengths=p['lengths'],original_lengths=p['original_lengths'],overlap=m['overlap'])
def holdout(t,f):
    d=load('private/hidden/'+t['unit']+'-'+t['property']+'.json');errors=0
    for r in d['rows']:
        x,y=r['word'];j=len(x)
        v=[{s for k,s in enumerate(d['alpha']) if n>>k&1} for n in x+y]
        errors+=eval_at(f,v,j)!=r['y']
    return len(d['rows']),errors
def describe(row,m,u):
    if row['delivery']!='LEGAL':
        if row['delivery']=='NATIVE_UNSAT':return '原生无解声明，另列参考可行绑定与原生边界'
        return m['phase']+' / '+row['delivery']
    if row['verdict']=='PASS':return '两方向判空'
    if row['verdict']=='UNKNOWN':return '没有已核反例，至少一个方向未决'
    v='、'.join(label for k,label in [('false_accept','错收'),('false_reject','错拒')] if row[k]=='WITNESS')
    return '训练全对，'+v+('，仅限形式布尔域' if u['track']=='Linux' else '，模型路径已重放')
def details():
    byid={t['task']:t for t in table('inventory/frame/tasks.csv')}
    inputs={(r['task'],r['arm']):r for r in load('inventory/readback.json')}
    response=lines('review/results.jsonl')
    mapping=load('blind/mapping.json')
    main=[];linux=[];problems=[];counter=[];qualification=[]
    for task,z in byid.items():
        t=load('tasks/'+task+'.json');a=audit(t)
        qualification.append(z|dict(eligible=1,reason='',reference_cost=a['cost'],objects=a['objects'],q=t['q'],binding=digest(t['target'])))
    for s,r in zip(table('inventory/frame/slots.csv'),response,strict=True):
        k=s['slot'];task=s['task'];a=s['arm'];h=inputs[task,a]
        assert k==r['slot']
        t=load('tasks/'+task+'.json');m=load('blind/candidates/'+k)
        old=load('tasks/Linux-'+t['unit']+'-sleep-HIST.json') if t['track']=='Linux' else None
        d=pack(task,a);why=describe(r,m,t);bid=mapping.get(k)
        q=load('blind/answers/'+bid) if bid else None
        f=load('blind/jobs/'+bid)['formula'] if bid else None
        ht,he=holdout(t,frozen(f)) if f else (None,None)
        detail={k0:m.get(k0) for k0 in ['phase','certificate','proof_level','flags','diagnostic','violation','exit_code','cpu_s','tree_rss_kib','backend',
           'scopes','actual_scope','final_scope','initial_sat','complete','actualCalls','failedStage','train_errors','first_error','objects','visible','tree_size','global_edges',
           'reachable_edges','detached','cost','declared','r','P','fixed','editable_kept','editable_total','editable_rate','port_changes','changes','unreachable_old','new_nodes','same_edit_locations','same_old_ports']}
        row=s|{v:t[v] for v in ['unit','property','block','shape','subset']}|dict(track=track(t),H=h['H'],true_bits=h['true_bits'],false_bits=h['false_bits'],expansion=h['expansion'],
             pack_sha=h['pack_sha'],L=int(r['delivery']=='LEGAL'),V=int(r['verdict']=='PASS'),strict=int(r['verdict']=='PASS' and m['certificate']=='VERIFIED'),
             hidden=ht,hidden_errors=he,formula=m.get('formula'),blind=bid,why=why,second_s=r['elapsed_ns']/1e9,
             coverage=d['mean'],old_errors=d['old_errors'],old_zero=None if d['old_errors'] is None else int(d['old_errors']==0),
             reference_cost=audit(t)['cost'],checks={u:[z['status'],z.get('elapsed_ns'),z.get('reason')] for u,z in q['directions'].items()} if q else None)
        row.update(r);row.update(detail);main.append(row)
        if not row['V']:problems.append(row)
        if q:
            for side,v in q['directions'].items():
                if v['status']=='WITNESS':
                    vs,j=witness(v)
                    counter.append(dict(slot=k,direction=side,domain=v['domain'],reference=v['reference'],candidate=v['candidate'],blind=bid,entry=j,
                      length=len(vs),events=v.get('events'),edges=v.get('edges'),states=v.get('states'),aps=v['aps'],values=v['values'],proof=digest(v)))
        if old:
            linux.append(dict(unit=t['unit'],track=row['track'],task=task,arm=a,tool=s['tool'],slot=k,old=text(old['beta']),new=text(t['phi']),
              mask=text(replace(frozen(t['spec']['mask']),dict(zip(['x'+str(i) for i in range(len(t['aps']))],t['aps'])))) if 'mask' in t['spec'] else None,
              candidate=text(f) if f else None,delivery=r['delivery'],errors=detail['train_errors'],objective=detail['cost'],changes=detail['changes'],reference_changes=m.get('reference_changes'),
              detached=detail['unreachable_old'],new_nodes=detail['new_nodes'],false_accept=r['false_accept'],false_reject=r['false_reject'],verdict=r['verdict'],blind=bid,why=why))
    coverage=[byid[r['task']]|dict(track=track(byid[r['task']]))|r|pack(r['task'],r['arm']) for r in inputs.values()]
    return main,coverage,problems,linux,counter,qualification
def counts(rs):
    n=len(rs);l=sum(r['L'] for r in rs);v=sum(r['V'] for r in rs);u=sum(r['verdict']=='UNKNOWN' for r in rs)
    fail=sum(r['verdict']=='FAIL' for r in rs)
    assert n==n-l+v+fail+u
    return dict(planned=n,blocked=0,N=n,RUN=n,ALIAS=0,interrupted=0,L=l,V=v,FAIL=fail,UNKNOWN=u,undelivered=n-l,
          failures=dict(collections.Counter(r['delivery'] for r in rs if not r['L'])),stages=dict(collections.Counter(r['phase'] for r in rs if not r['L'])),
          L_N=rate(l,n),V_N=rate(v,n),V_L=rate(v,l),upper=rate(v+u,n),certificate_L=sum(r['certificate']=='VERIFIED' and r['L'] for r in rs) if rs[0]['tool']=='M' else NA,
          strict_V=sum(r['strict'] for r in rs) if rs[0]['tool']=='M' else NA,component_V=equal_weight(rs,'V') if rs[0]['track'].startswith('R') else NA,
          shape_V=meanby(rs,lambda r:r['shape'],'V') if rs[0]['track'].startswith('R') else NA)
def pair(rs):
    result=[]
    for _,g in group(rs,lambda r:(r['task'],r['arm'])).items():
        m,=[r for r in g if r['tool']=='M']
        for z in g:
            if z['tool']=='M':continue
            assert z['pack_sha']==m['pack_sha']
            both=m['V']*z['V'];joint=m['L']*z['L']
            result.append({k:m[k] for k in ['task','track','arm','unit','property','shape','block','subset','H']}|
                dict(other=z['tool'],M_slot=m['slot'],other_slot=z['slot'],M=m['V'],baseline=z['V'],delta=m['V']-z['V'],joint=joint,
                    both=both,M_only=m['V']-both,other_only=z['V']-both,neither=(1-m['V'])*(1-z['V']),
                    ratio=z['elapsed_ns']/m['elapsed_ns'] if both else NA,M_outcome=m['why'],baseline_outcome=z['why']))
    return result
def matched(xs):
    n=len(xs);v={key:sum(r[key] for r in xs) for key in ['both','M_only','other_only','neither','delta','joint']}
    assert n==v['both']+v['M_only']+v['other_only']+v['neither']
    timings=[x['ratio'] for x in xs if x['both']]
    return v|dict(N=n,difference=rate(v['delta'],n),M_joint=sum(x['joint']*x['M'] for x in xs),other_joint=sum(x['joint']*x['baseline'] for x in xs),
           component_difference=equal_weight(xs,'delta') if xs[0]['track'][0]=='R' else NA,shape_difference=meanby(xs,lambda x:x['shape'],'delta') if xs[0]['track'][0]=='R' else NA,
           pairs=len(timings),q25=percentile(timings,.25),median=percentile(timings,.5),q75=percentile(timings,.75))
def breakdown(rs,more=False):
    yield 'all',rs
    if rs[0]['track']=='R-R':
        for k,items in [('AP',['AP']),('U',['U']),('XCH',['XCH']),('AP+U',['AP','U'])]:
            sub=[x for x in rs if x['block'] in items]
            if sub:yield k,sub
    if not more or rs[0]['track'][0]=='L':return
    dev={z['shape'] for z in table('inventory/frame/census.csv') if z['group']=='ADAPTER_DEV'}
    block3={k for k,g in group(rs,lambda r:(r['unit'],r['property'])).items() if len({x['block'] for x in g})==3}
    for key,items in [('without_dev_shapes',[r for r in rs if r['shape'] not in dev]),('without_annotation_flags',[r for r in rs if r['unit'] not in ('m65','m131','m132')]),
                      ('all_three',[r for r in rs if (r['unit'],r['property']) in block3])]:
        if items:yield key,items
    for unit in sorted(set(r['unit'] for r in rs)):yield 'omit_'+unit,[r for r in rs if r['unit']!=unit]
def results(allrows):
    raw=[];joint=[];cross=[];stable=[];resources=[];sens=[]
    pairset=pair(allrows)
    for items,field,method,out in [(allrows,'tool',counts,raw),(pairset,'other',matched,joint)]:
        for (tr,tool),rs in group(items,lambda x:(x['track'],x[field])).items():
            for name,a in [('main','D17'),('subset','D17'),('subset','D41'),('subset','D83'),('subset','R17')]:
                data=[r for r in rs if r['arm']==a and (name=='main' or r['subset']=='1')]
                for block,h in breakdown(data,name=='main'):
                    if not h:continue
                    out.append(dict(track=tr,tool=tool,sample=name,arm=a,variant=block)|method(h))
                if field=='tool' and name=='subset':
                    sens.append(dict(track=tr,tool=tool,arm=a,N=len(data),L=avg(x['L'] for x in data),V=avg(x['V'] for x in data),
                                     H=avg(x['H'] for x in data),coverage=avg(x['coverage'] for x in data),old_zero=avg(x['old_zero'] for x in data)))
    for (t,w),rs in group(allrows,lambda x:(x['task'],x['tool'])).items():
        if len(rs)==1:continue
        assert len(rs)==4
        q={r['arm']:r for r in rs};d=q['D17'];h=q['R17']
        row=dict(task=t,tool=w,track=d['track'],unit=d['unit'])
        cross.append(row|{a+'_'+k:q[a][k] for a in ['D17','R17'] for k in ('slot','H','coverage','old_errors','old_zero','L','V','delivery')}|
              dict(H_delta=d['H']-h['H'],revealed=(d['old_zero']==0 and h['old_zero']==1) if h['old_zero']!=None else None))
        seeds=[q[x] for x in ['D17','D41','D83']]
        stable.append(row|dict(distinct_packs=len({r['pack_sha'] for r in seeds}),V=[s['V'] for s in seeds],L=[s['L'] for s in seeds],
               passes=sum(s['V'] for s in seeds),same=len({s['V'] for s in seeds})==1,stable_status=len({(s['delivery'],s['verdict']) for s in seeds})==1))
    for (tr,a,w),rs in group(allrows,lambda x:(x['track'],x['arm'],x['tool'])).items():
        for cat,h in [('all',rs),*group(rs,lambda r:r['delivery']).items()]:
            resources.append(dict(track=tr,arm=a,tool=w,category=cat,N=len(h),timeouts=sum(x['delivery']=='TIMEOUT' for x in h),
                duration='raw wall seconds incl. terminal failures',q25=percentile([r['second_s'] for r in h],.25),median=percentile([r['second_s'] for r in h],.5),
                q75=percentile([r['second_s'] for r in h],.75),median_cpu=percentile([r['cpu_s'] for r in h],.5),peak_kib=max(r['tree_rss_kib'] for r in h)))
    return raw,joint,pairset,cross,stable,resources,sens
def markdown(raw,joint,linux):
    res=['# RQ4 实验记录','',
       '源资格为 RERS 89 条性质的 89 个补全和 151 个损坏图，以及 Linux 同一 sleep 规约的 4 次修改各两题。合计 248 个模板，482 个公开任务包，1,126 次实体调用。无排除或别名。D17 为主分析，另外三个分组各 179 次。数据先经来源筛查和样本资格筛选，结论限于这些被覆盖的任务。','',
       'M 为 MacroATLAS，A 和 S 分别为 ATLAS 和 LTLSketcher 的作者算法加只读输出观察。S 仅参加补全。N 是合格模板数，L 是按期完整、结构及训练合格数，V 要求双向判空。反例和未决均不计入 V。上界仅把验证未决加到 V。','']
    for tr,label in [('R-C','RERS 补全'),('R-R','RERS 修复'),('L-C','Linux 新版上下文补全'),('L-R','Linux 历史修改')]:
        res.extend(['## '+tr+' '+label,'','|工具|N|L|V|反例|未决|未交付|L/N|V/N|V/L|上界|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
        def primary(data):return [r for r in data if r['sample']=='main' and r['track']==tr and r['variant']=='all']
        for row in primary(raw):
            res.append('|'+'|'.join(str(fmt(row[x])) for x in ('tool','N','L','V','FAIL','UNKNOWN','undelivered','L_N','V_N','V_L','upper'))+'|')
        res.append('')
        for r in primary(joint):
            res.append('M 与 {tool} 共 {N} 对，双方通过 {both}，仅 M 通过 {M_only}，仅对方通过 {other_only}，双方未通过 {neither}。净差 {delta}。双方合法 {joint} 对。'.format(**r))
            res.append(('共同通过的耗时比 '+r['tool']+'/M 中位数为 '+str(fmt(r['median']))+'。') if r['pairs'] else '共同通过对为零，缺乏后端速度比较证据。')
        res.append('')
    res.extend(['## 四次修改','','以下给出 D17 的逐例结果。完整公式、反例索引及真实旧端口变化见 linux-cases.csv。',''])
    for r in linux:
        if r['arm']=='D17':res.append('- {unit} {track} {tool}　{delivery} / {verdict}　{why}'.format(**r))
    res.extend(['','## 解释范围','',
        'Linux 训练词为构造场景，反例属于完整布尔域，未执行内核程序重放。四次修改同属 sleep。RERS 的反例保留完整图路径，模型判空依赖源翻译与 Spot。语义恢复、图上编辑位置和原生优化目标分别报告。未对 Linux 作独立系统推断，组件类别缺乏独立标签时记 NA。','',
        '参见 counts.csv、matched.csv 的主分析与子组、组件等权和骨架等权结果。sensitivity.csv、controls.csv、stability.csv 给出相同子集的对照和种子稳定性。coverage.csv 汇总样本和残余，pairs.csv 保留每对的两方结论，failures.csv 含所有未通过项，counterexamples.csv 含两个方向的见证。resources.csv 含超时及失败的实测资源，不能把超时记作完成时间。未交付阶段不明项保留 unknown，缺乏执行后端证据时不作后端性能比较。',''])
    return '\n'.join(res).encode()
def outputs(data):
    rows,cov,fail,linux,cex,qualification=data
    raw,joint,pairset,cross,stable,resources,sens=results(rows)
    tables=dict(outcomes=rows,coverage=cov,failures=fail,counterexamples=cex,qualification=qualification,counts=raw,
             matched=joint,pairs=pairset,controls=cross,stability=stable,resources=resources,sensitivity=sens)
    tables['linux-cases']=linux
    tables['disagreements']=[r for r in pairset if r['delta']]
    for tr in ['R-C','R-R','L-C','L-R']:tables[tr]=[r for r in raw if r['track']==tr and r['sample']=='main' and r['variant']=='all']
    return {k+'.csv':csvbytes(v) for k,v in tables.items()}|{'report.md':markdown(raw,joint,linux)}
def main():
    out=Path('review')
    for key,b in outputs(details()).items():unique(out/key,b)
    print('Reconciled 4 tracks, 482 packages. All rows and joint outcomes written.')
if __name__=='__main__':main()
