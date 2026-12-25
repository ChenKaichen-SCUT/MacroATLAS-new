from base import *
from sample import full
from string import ascii_lowercase as letters
def constraints(s):
    declarations=[];facts=[]
    if 'mask' in s:
        def emit(z,path):
            if z=='?1':return
            if type(z)==str:facts.append(path+' = '+z);return
            facts.append(path+' in '+LABEL[z[0]])
            for k,c in enumerate(z[1:]):emit(c,path+'.'+'lr'[k])
        emit(s['mask'],'root')
    else:
        for v in sorted(s['names']):declarations.append('one sig '+v+' extends '+LABEL[s['names'][v]]+' {}')
        root=s['root'];facts=['root = '+root,root+'.l = '+s['fixed']]
        if s['all_required']:facts.extend(k+' in root.*(l+r)' for k in sorted(s['names']))
        facts.append('maxsome[2] subDAG[root] & ('+' + '.join('->'.join(e) for e in s['pairs'])+')')
    return '\n'.join(declarations+['fact {']+['    '+x for x in facts]+['}'])+'\n'
def material(common):
    posneg=''
    for y in [1,0]:
        for v,j,w in common['traces']:
            if y==v:posneg+=';'.join(','.join(s) for s in w)+'::'+str(j)+'\n'
        posneg+='---\n'
    s=common['structure']
    files={'input.trace':posneg+','.join(common['operators'])+'\n---\n['+str(common['q'])+']\n---\n---\n'+constraints(s)}
    if 'mask' in s:
        files['sketch.trace']=posneg+'---\n'+','.join(letters[:len(common['aps'])])
        files['argument.txt']=show(subst(s['mask'],dict(zip(common['aps'],letters))))
    return files
def prepare(task,arm,sel,pool,info):
    aps=task['aps'];alphabet=pool['alpha'];mapping=[alphabet.index(x) for x in aps]
    rows=pool['rows'];name=task['task']
    H=max([2]+sel['lengths']);questions=[]
    for i in sorted(sel['ids'],key=lambda i:(-info['labels'][i]['y'],rank('serialize',name,rows[i]['word']))):
        v,j=full(rows[i]);cycle=v[j:]
        aligned=(v+cycle*H)[:H]
        words=[''.join('1' if ((r>>k)&1) else '0' for k in mapping) for r in aligned]
        questions.append([info['labels'][i]['y'],H-len(cycle),words])
    bundle=dict(aps=['x'+str(i) for i in range(len(aps))],traces=questions,operators=['G','F','!','U','&','|','->','X'],q=task['q'],structure=task['spec'])
    identity=obj([bundle,aps])[:24];root=Path('public_inputs')/identity
    files={k:v.encode() for k,v in material(bundle).items()}|{'common.json':encode(bundle)+b'\n'}
    if root.exists():
        for k,b in files.items():assert (root/k).read_bytes()==b
    else:
        root.mkdir()
        for k,b in files.items():(root/k).write_bytes(b)
    proof=['tasks/'+name+'.json','sampling/'+name+'.json',task['pool'],'source/checked/'+task['unit']+'.json',
            'inventory/'+('rers' if task['track']=='RERS' else 'linux')+'-embedding.json']
    save('private/proofs/'+name+'-'+arm+'.json',dict(task=name,arm=arm,pack=identity,selected=sel,evidence={k:hashlib.sha256(Path(k).read_bytes()).hexdigest() for k in proof}))
if __name__=='__main__':
    for row in table('kit/anchors/tasks.csv'):
        d=read('tasks/'+row['task']+'.json');info=read('sampling/'+row['task']+'.json')
        p=read(d['pool'])
        for arm,z in info['packs'].items():prepare(d,arm,z,p,info)
