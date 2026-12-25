"""Unscored manifest. No access to study tasks or source data."""
from serialize import material
from base import save,H,obj,Path,sys,re
def cases():
    for name,spec in [('multi',{'mask':['G',['&','x0','?1']]}),
                      ('shared',dict(root='G0',fixed='And0',names={'G0':'G','And0':'&'},pairs=[['And0','x0'],['G0','And0']],all_required=True))]:
        yield name,dict(aps=['x0','x1'],traces=[[1,0,['11','11']],[0,0,['10','10']],[0,0,['01','01']],[0,1,['11','00']]],
                      operators=['G','F','!','U','&','|','->','X'],q=3,structure=spec)
def make(tag):
    root=Path(tag);root.mkdir()
    plan=[]
    for name,common in cases():
        files=material(common)
        for tool in ['M','A0','A']+(['S0','S'] if 'mask' in common['structure'] else []):
            s=tool.startswith('S')
            data=files['sketch.trace' if s else 'input.trace'].encode()
            sketch=files['argument.txt'] if s else ''
            h=H(data);f=h+'.trace';(root/f).write_bytes(data)
            plan.append(dict(slot=name+'-'+tool,tool=tool,file=f,trace=h,input_sha=obj([h,sketch]) if s else h,sketch=sketch))
    save(root/'calls.json',dict(probe=True,digest=obj(plan),calls=plan))
if __name__=='__main__':
    assert re.fullmatch('trial[0-9]+',sys.argv[1])
    make(sys.argv[1])
