from delivery import *
from blind import product_case,explicit
from logic import *
rec=load("recalc.json")
old=Path(os.environ["OLD"])/"rq4"
k=Model("m217")
out=[]
path=load(old/"validation/cc52a9c576859c60c9e324c3.json")["products"]["false_reject"]
for kind in ['repair','completion']:
 for v in rec[kind]:
  if kind=='completion' and v["pid"]!=11:continue
  p=load(old/f'private/m217/{v["pid"]}/{kind}/plan.json')
  aps=p['aps']
  for f in v.get('feasible_best_asts',[]) or [load(old/'delivery'/(v['pack']+'-'+a+'.json'))['formula'] for a in 'MS' if a in v]:
   f=replace(tup(f),dict(zip(['x'+str(j) for j in range(len(aps))],aps)))
   ref=tup(p['phi']);q=dict(product_case(dict(model=[k.n,k.start,k.edges],candidate=f,ref=ref,aps=aps)))
   assert any(t['exists'] for t in q.values())==(v['pid']==11)
   row=dict(pack=v['pack'],kind=kind,formula=f,products=q,paths=[])
   if v['pid']==11:
    for w in [rec['joint_11_counterexample'],path if kind=='completion' else rec['repair_11_counterexample']]:
     states,ev=k.walk(w['edges'],w['loop']);j=w['loop']*2
     assert explicit(ref,ev,j) and not explicit(f,ev,j)
     vals=['&'.join(('' if e==x else '!')+'"'+x+'"' for x in aps) for e in ev]
     word=spot.parse_word(';'.join(vals[:j]+['cycle{'+ ';'.join(vals[j:])+'}']))
     assert spot.translate(infix(ref)).intersects(word.as_automaton()) and not spot.translate(infix(f)).intersects(word.as_automaton())
     row['paths'].append(dict(edges=w['edges'],states=states,events=ev,loop=w['loop'],projection=[''.join(str(int(e==x)) for x in aps) for e in ev],aps=aps,first_disagreement=0,reference=True,candidate=False))
   out.append(row)
save('old-products.json',out)
print(len(out))
