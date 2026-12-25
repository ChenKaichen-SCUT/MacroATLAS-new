"""Disjoint optional diagnostic pool. No residual or learning data is read."""
from rers import *
from kernel_data import pool as linux_pool
from sample import look,full
def main():
    tasks=table('kit/anchors/tasks.csv')
    metadata=[]
    for m in sorted({x['unit'] for x in tasks}):
        if m.startswith('m'):
            g=source(Path('upstream/RERS_LTL')/(m+'.nusmv'))[0]
            raw=paths(g,m,True)
        else:
            doc,=[x for x in read('kit/anchors/linux.json') if x['case']==m]
            raw,h,alpha=linux_pool(doc,True)
        save('private/hidden/'+m+'.json',raw)
        for row in tasks:
            if row['unit']!=m or row['block']!='C':continue
            t=read("tasks/"+row['task']+'.json')
            tr=read(t['pool']);phi=tup(t['phi']);alpha=tr['alpha']
            if m.startswith('m'):h=to_pool(raw,atoms(phi),set(alpha))
            core={w['core'] for w in tr['rows']};allwords={obj(w['word']) for w in tr['rows']}
            loops={w['raw_loop'] for w in tr['rows']}
            eligible=[w for w in h if w['core'] not in core and obj(w['word']) not in allwords]
            for w in eligible:
                v,j=full(w)
                w['y']=evaluate(phi,look(v,alpha),len(v),j)&1
            order=sorted(eligible,key=lambda w:(w['raw_loop'] in loops, rank('hidden-v1',m,row['property'],w['word'])))
            keep=[x for y in (0,1) for x in [v for v in order if v['y']==y][:64]]
            save('private/hidden/'+m+'-'+row['property']+'.json',dict(alpha=alpha,rows=keep))
            metadata.append(dict(unit=m,property=row['property'],attempts=len(raw),available=len(eligible),positive=sum(x['y'] for x in keep),
               negative=sum(1-x['y'] for x in keep),shared_raw_loop=sum(x['raw_loop'] in loops for x in keep)))
    writecsv('inventory/hidden.csv',metadata)
    print(len(metadata),'source pools. held out',sum(x['positive']+x['negative'] for x in metadata))
if __name__=='__main__':main()
