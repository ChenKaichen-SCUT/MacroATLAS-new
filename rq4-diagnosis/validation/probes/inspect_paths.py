from native import *
# Controls live only on the diagnostic host.
samples=[('m34','arithmetic',[[2,8],[5,8],[4,8]]),('m85','arithmetic',[[7],[2,19,7]]),('m217','data-structures',[[0],[0,2,0]])]

def branch(k,d,lang,paths,tool):
    c=lang=='C'
    suffix='.c' if c else '.java'
    src=k.file(suffix).read_text().splitlines()
    obs=d/'instrument'
    obs.mkdir(exist_ok=True)
    name='calculate_output' if c else 'calculateOutput'
    block=''
    targets={}
    code=[]
    for num,line in enumerate(src,1):
        m=re.search('void ('+name+'[a-z0-9]*)\\(',line)
        if m and '{' in line:block=m[1]
        if 'if(' in line and block and line.rstrip().endswith('{'):
            expr=line[line.index('if(')+2:line.rindex('{')].strip()
            targets[num]=[block,sorted(set(re.findall(r'\ba[0-9]+\b',expr)))]
            emit=f'fprintf(stderr,"G{num} ");' if c else f'System.err.print("G{num} ");'
            line+=emit
        code.append(line)
    f=obs/('instrument.c' if c else tool.cls+suffix)
    f.write_text('\n'.join(code)+'\n')
    if c:
        exe=obs/'trace'
        if not exe.exists():sp.run(['gcc','-O0','-std=c99','-fsanitize=undefined','-fno-sanitize-recover=all',f,'-o',exe],check=True)
    else:
        if not (obs/(tool.cls+'.class')).exists():sp.run(['javac','-J-Xmx5g','-d',obs,f],check=True)
    def run(path):
        syms=k.symbols(path)
        if c:
            nums=[k.code[i] for i in syms]
            data='\n'.join(map(str,nums+[-1]))+'\n'
            normal=sp.run([d/'raw'],input=data,capture_output=True,text=True)
            alt=sp.run([exe],input=data,capture_output=True,text=True)
            assert alt.stdout==normal.stdout and normal.returncode==254 and not 'runtime error' in alt.stderr,alt.stderr[-320:]
            calls=[int(v) for v in re.findall(r'G(\d+)',alt.stderr)]
            return dict(input=nums,stdout=normal.stdout.splitlines(),stderr=normal.stderr.splitlines(),code=normal.returncode,
                        guards=[[n,*targets[n]] for n in calls])
        data='D '+' '.join(syms)+'\n'
        def read(cmd):
            result=sp.run(cmd,input=data,capture_output=True,text=True,check=True)
            fields,reset,*records=result.stdout.splitlines()
            assert records[-1]=='END' and reset==tool.start and result.stderr==''
            return [x.split('\t') for x in records[:-1]]
        records=read(tool.cmd)
        probes=read(['java','-cp',str(obs)+':'+str(d),'Bridge',tool.cls])
        steps=[]
        for before,marked in zip(records,probes,strict=True):
            assert before[:3]==marked[:3] and before[4:6]==marked[4:6]
            ids=[int(n) for n in re.findall(r'G(\d+)',marked[6])]
            steps.append(dict(index=int(before[0]),input=before[2],pre=before[1],post=before[4],status=before[3],
                            stdout=before[5],stderr=before[6],guards=[[i,*targets[i]] for i in ids]))
        return dict(input=syms,steps=steps,code=0,reset=tool.start)
    return [dict(path=z,**run(z)) for z in paths]

def dual(m,v,paths):
    k=Source(Path('r')/v/m)
    for lang,T in [('Java',Java),('C',C)]:
        d=Path('systems')/m/v/lang
        tool=T(k,d)
        prefixes=list(dict.fromkeys(tuple(z[:i]) for z in paths for i in range(len(z)+1)))
        snapshots=[]
        for p in prefixes:
            w=k.symbols(p)
            outputs=[]
            current=tool.start
            for i in range(len(w)):
                ys,after=tool.run(w[:i+1],True)
                if lang=='C':after=tool.snap()
                outputs.append(dict(index=i,input=w[i],pre=state_id(current),response=ys[-1],post=state_id(after)))
                current=after
                if ys[-1]=='REJECT':break
            matches=len(outputs)==len(p) and all(k.steps[e][2]==y['response'] for e,y in zip(p,outputs))
            obs={}
            if matches:
                for x in k.inputs:
                    ys,state=tool.run(w+[x],True)
                    obs[x]=ys[-1]
            snapshots.append(dict(path=p,steps=outputs,values=current,matching=matches,suffixes=obs))
        info=branch(k,d,lang,prefixes,tool)
        mismatches=[]
        for i,z in enumerate(snapshots):
            for y in snapshots[:i]:
                def dest(x):return k.steps[x['path'][-1]][3] if x['path'] else k.init
                if not z['matching'] or not y['matching'] or dest(z)!=dest(y):continue
                changes=[[name,a,b] for name,a,b in zip(tool.fields,y['values'].split(','),z['values'].split(',')) if a!=b]
                diffs={x:[y['suffixes'][x],z['suffixes'][x]] for x in k.inputs if z['suffixes'][x]!=y['suffixes'][x]}
                mismatches.append(dict(state=dest(z),first=y['path'],second=z['path'],changed=changes,differences=diffs))
        save(d/'histories.json',dict(snapshots=snapshots,native=info,compare=mismatches,fields=tool.fields))
        print(m,lang,[(x['first'],x['second'],x['changed'][:1],len(x['differences'])) for x in mismatches],flush=True)
        tool.close()
if __name__=='__main__':
    for a in samples:dual(*a)
