from pilot import *
items=api.E23.sets_regression()
net=load(40000);base=net.state_dict()
rows=[]
for s in ['S01','S02','S03','S04']:
 ck=torch.load(r/f'ZCode-A/runs/F20P_{s}_1401_s400.pt',map_location='cpu',weights_only=True)
 m=model_x1.CTCNet()
 m.load_state_dict({k:0.5*(x+ck['model'][k]) for k,x in base.items()},strict=True);m.eval()
 for x in api.E27.human_items(s)+items:
  t,act=score(m,x['pcm'])
  gold=truth(x['ref_v']) if x['ref_v'] else (x.get('intent'),(x.get('answer') or '').strip())
  rows.append(dict(fold=s,group=x['set'],pcm=hashlib.sha256(x['pcm'].tobytes()).hexdigest(),id=x['id'],top=t,hit=int(truth(t)==gold),exact=int(t==x['ref_v']),act=act))
 dump('blend.csv',rows)
for g in ['all']+sorted(set(x['group'] for x in rows)):
 a=[x for x in rows if (x['group'].startswith('S') if g=='all' else x['group']==g)]
 print(g,len(a),sum(x['hit'] for x in a),sum(x['exact'] for x in a),collections.Counter(x['hit'] for x in a if x['act']=='confirm'))
