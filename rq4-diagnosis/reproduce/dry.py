"""Synthetic receipts, with no learning. All component identities are fictional."""
from analysis_tables import tables
from sampling import *
from tempfile import TemporaryDirectory
from copy import deepcopy

def run():
    agenda=[];records=[]
    plan=dict(candidate='v',grades={'north':'T','south':'T'},calls=0,imported=['x0'],seed=[17,41,83])
    for j in range(24):
        s=dict(pack_id='x'+str(j),component_id='north' if j<12 else 'south',property_id=str(j),
               grade='T',pool='completion_three' if j%2 else 'repair_pair',tool_order='SAM' if j%2 else 'AM',
               seed='17',train_bundle_sha256=hashof(j))
        agenda.append(s)
        records+=[s|dict(tool=t,candidate='v',delivery='SOE' if t=='A' else 'VALID',
                 stage='NO_QUERY' if t=='A' else 'ok',equiv='NA' if t=='A' else 'UNKNOWN' if j<12 else 'PASS',wall_s='1') for t in s['tool_order']]
    plan['calls']=len(records)
    initial=tables(plan,agenda,records)
    assert any(x['N'] and x['V']==0 for x in initial['strata'])
    assert any(x['N']==0 and x['V_N']=='NA' for x in initial['strata'])
    assert any(x['systems']==2 for x in initial['component_sensitivity'])
    assert any(x['joint_s']=='NA' for x in initial['contrasts'])
    checks={}
    for label,values in [('missing',records[1:]),('repeat',records[:-1]+records[:1]),('order',records[::-1]),
                         ('component',[records[0]|dict(component_id='south'),*records[1:]]),
                         ('grade',[records[0]|dict(grade='P'),*records[1:]]),
                         ('wrong_build',[records[0]|dict(candidate='w'),*records[1:]])]:
        try:tables(plan,agenda,values)
        except AssertionError:checks[label]='refused'
        else:raise ValueError(label)
    half=agenda[:12]
    empty=tables(plan|dict(calls=len(records)//2),half,records[:len(records)//2])
    assert all(r['N']==0 for r in empty['strata'] if r['component']=='south')
    # A directed stem with a dead branch and no cycle through reset.
    graph=object.__new__(Model)
    graph.name='synthetic';graph.start=0
    graph.edges=[(0,'ia','ob',1),(1,'ia','ob',2),(2,'ia','ob',1),(0,'ic','od',3)]
    graph.out={0:[0,3],1:[1],2:[2],3:[]}
    graph.access=graph.bfs(0)
    graph.close={0:([0],[1,2]),1:([],[1,2]),2:([],[2,1])}
    graph.logs=lambda:iter([(1,[3],[],[]),(2,[0],[],[1,2])])
    w=dict(edges=[0,1,2],loop=1)
    rows,counts=pool(graph,dict(id=0,pos=w,neg=w),dict(repair={}))
    assert counts['log_length_or_dead']==1 and counts['model_draws']==4000 and counts['product_draws']==360
    for source,line,path,j in rows:graph.walk(path,j)
    return dict(components=2,calls=len(records),zero_component=True,rejected=checks,generator=counts)
if __name__=='__main__':
    result=run()
    print(result)
    if len(sys.argv)==1:save('out/protocol/dry.json',result)
