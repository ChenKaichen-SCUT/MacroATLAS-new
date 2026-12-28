from pathlib import Path
import hashlib,sys,json
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root/'concrete'))
from source import parse,identity
def check():
    checks=[]; orig={}; seen=set()
    for line in Path(sys.argv[1]).open():
        row=json.loads(line); task=row['task']; d=root/'inputs'/task
        assert task not in seen; seen.add(task)
        meta=json.loads((d/'meta.json').read_text())
        x=parse((d/'original.trace').read_bytes())['inv']
        assert row['inventory']==meta['inventory']==identity(x),task
        (d/'oracle-spans.json').write_text(json.dumps(row['spans'],separators=(',',':'))+'\n',encoding='utf8')
        h=hashlib.sha256()
        for _,p,j,word in x['rows']:
            h.update((str(int(p))+','+str(j)+','+';'.join(word)+'\n').encode('ascii'))
        orig[task]=(len(x['rows']),h.hexdigest(),meta['tools'])
        checks.append([task,row['inventory'],orig[task][1]])
    assert len(seen)==623
    for tool,n in zip('FS',[623,138]):
        found=set()
        for line in (root/'protocol'/(tool+'.readback')).read_text().splitlines():
            task,count,h=line.split()
            assert task not in found and (int(count),h)==orig[task][:2] and tool in orig[task][2],task
            found.add(task)
        assert len(found)==n,(tool,len(found))
    print('623 full semantic inventories equal, 623 F and 138 S readbacks equal')
    (root/'protocol'/'agreement.json').write_text(json.dumps(checks,indent=1)+'\n',encoding='utf8')
if __name__=='__main__': check()
