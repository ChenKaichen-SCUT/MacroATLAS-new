"""Reverse reader. Does not import the generator, serializers, solvers or results."""
from oracle import *
from structure import audit,labels
from rers_check import ranked,canon
from string import ascii_lowercase
import subprocess as sp
def blob(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(o):return hashlib.sha256(json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def equal(a,i,b,j):
    k=l=0;seen=set()
    while (k,l) not in seen:
        assert a[k]==b[l],(k,l)
        seen.add((k,l))
        k=k+1 if k+1<len(a) else i
        l=l+1 if l+1<len(b) else j
    return len(seen)
def verify_shape(code,s):
    body=code.strip().splitlines()
    prefix=body.index('fact {')
    assert body[-1]=='}'
    expressions=[x.strip() for x in body[prefix+1:-1]]
    if 'mask' in s:
        assert prefix==0
        expected={}
        for path,f in locations(frozen(s['mask'])):
            if f=='?1':continue
            expected['root'+''.join('.'+k.lower() for k in path)]=('=',f) if isinstance(f,str) else ('in',f[0])
        for st in expressions:
            u,op,v=st.split()
            assert expected.pop(u)==(op,labels[v] if op=='in' else v)
        assert not expected
    else:
        names={}
        for st in body[:prefix]:
            a,b=re.fullmatch(r'one sig (\w+) extends (\w+) \{\}',st).groups()
            assert a not in names and a.rstrip('0123456789')==b
            names[a]=labels[b]
        assert names==s['names']
        assert expressions[:2]==['root = '+s['root'],s['root']+'.l = '+s['fixed']]
        assert sorted(expressions[2:-1])==sorted(k+' in root.*(l+r)' for k in names if s['all_required'])
        goal=re.fullmatch(r'maxsome\[2\] subDAG\[root\] & \((.+)\)',expressions[-1])
        assert sorted(e.split('->') for e in goal[1].split(' + '))==s['pairs']
def decode(tr,n):
    rows=[]
    for flag,section in zip([1,0],tr[:2]):
        for line in section.splitlines():
            vals,j=line.split('::')
            seq=vals.split(';')
            assert all(re.fullmatch('[01]'+',[01]'*(n-1),s) for s in seq)
            rows.append([flag,int(j),[s.replace(',','') for s in seq]])
    return rows
def inspect(t,arm,pack,root,pool,info):
    bundle=read(root/'common.json');aps=t['aps'];n=len(aps);xs=['x'+str(i) for i in range(n)]
    a=(root/'input.trace').read_text().split('---\n')
    assert len(a)==6 and a[2]=='G,F,!,U,&,|,->,X\n' and not a[4] and a[3]=='['+str(t['q'])+']\n'
    verify_shape(a[-1],t['spec'])
    words=decode(a,n)
    assert bundle==dict(aps=xs,traces=words,operators=a[2].strip().split(','),q=t['q'],structure=t['spec'])
    assert len(words)==32 and sum(x[0] for x in words)==16
    expected=pack['ids']
    assert len(set(expected))==32
    def key(k):return pool['rows'][k]['word']
    expected=sorted(expected,key=lambda k:(-info['labels'][k]['y'],ranked('serialize',t['task'],key(k))))
    assert len({digest(key(i)) for i in expected})==32
    H=max([2]+[sum(map(len,key(i))) for i in expected])
    positive=0;touch=0
    for (y,j,v),i in zip(words,expected,strict=True):
        assert len(v)==H and 0<=j<H
        pre,loop=key(i)
        assert j==H-len(loop)
        orig=[''.join(str(row>>pool['alpha'].index(p)&1) for p in aps) for row in pre+loop]
        assert canon(v,j)==(orig[:len(pre)],orig[len(pre):])
        touch+=equal(orig,len(pre),v,j)
        seq=[{p for p,b in zip(aps,e) if b=='1'} for e in v]
        assert y==info['labels'][i]['y']==eval_at(frozen(t['phi']),seq,j)
        positive+=sum(x.count('1') for x in v)
    ma=blob(root/'input.trace');sh=None
    if 'mask' in t['spec']:
        b=(root/'sketch.trace').read_text().split('---\n')
        assert len(b)==4 and b[:2]==a[:2] and not b[2].strip() and b[3]==','.join(ascii_lowercase[:n])
        sk=(root/'argument.txt').read_text()
        assert replace(parsefun(sk),dict(zip(ascii_lowercase,xs)))==frozen(t['spec']['mask'])
        sh=digest([blob(root/'sketch.trace'),sk])
    assert root.name==digest([bundle,aps])[:24]
    return dict(pack_sha=digest([bundle,aps]),ma=ma,s=sh,H=H,steps=touch,true_bits=positive,false_bits=n*H*32-positive,
                expansion=32*H/sum(pack['lengths']))
def main():
    calls=[]
    for t0 in csv.DictReader(open('kit/anchors/tasks.csv')):
        t=t0['task'];d=read('tasks/'+t+'.json')
        assert all(d[k]==v for k,v in t0.items())
        audit(d)
        assert d['aps']==sorted(d['aps'],key=lambda a:ranked('ap',d['track'],d['unit'],d['property'],a))
        pool=read(d['pool']);info=read('sampling/'+t+'.json')
        for arm,entry in info['packs'].items():
            path='private/proofs/'+t+'-'+arm+'.json';pp=read(path)
            assert all(blob(file)==h for file,h in pp['evidence'].items())
            assert pp['arm']==arm and pp['selected']==entry
            meta=inspect(d,arm,entry,Path('public_inputs')/pp['pack'],pool,info)
            calls.append(dict(task=t,arm=arm,data_proof_sha=blob(path),**meta))
    assert len(calls)==482
    Path('inventory/readback.json').write_text(json.dumps(calls,separators=(',',':'))+'\n')
    print('pack checks',len(calls),'distinct',len({r['pack_sha'] for r in calls}),'paired positions checked',sum(r['steps'] for r in calls))
if __name__=='__main__':main()
