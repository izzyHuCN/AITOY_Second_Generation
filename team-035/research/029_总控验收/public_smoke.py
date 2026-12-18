from audit29 import *
import sys,random,torch,tempfile,math
sys.path.insert(0,str(r/'ZCode-A'))
import resume_equiv_029 as m
torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
ok={x['sample_id']:x['sha256'] for x in read(q/'public_intersection_local_review.csv')}
rows=sorted([x for x in read(r/'ZCode-A/PORTABLE_PUBLIC_POOL_029.csv') if x['usage'] in ('a_phrase','c_general_trial') and ok.get(x['sample_id'])==x['file_sha256']],key=lambda x:x['file_sha256'])[:128]
assert len(rows)==128
for x in rows:
 p=d/x['audio_relpath']
 assert sha(p)==x['file_sha256']
 with wave.open(str(p)) as f:assert hashlib.sha256(f.readframes(f.getnframes())).hexdigest()==x['pcm_sha256']
cfg=rd(m.PIPE);seed=20261215
def make():
 torch.manual_seed(seed)
 net=m.model2.build('x1_109k')
 return net,torch.optim.AdamW(net.parameters(),lr=1e-4),random.Random(seed)
def run(trip,start,end):
 cache={}
 return [m.draw_and_step(*trip,rows,cfg,i,4,torch.device('cpu'),cache,root=d) for i in range(start+1,end+1)]
a=run(make(),0,8)
b=make();v=run(b,0,4)
with tempfile.TemporaryDirectory(dir=q) as tmp:
 p=P(tmp)/'step4.pt';meta={'source':'random_public_local','seed':seed}
 m.save_ckpt(p,*b,4,meta);c=make()
 assert m.load_ckpt(p,*c,meta)==4
 v+=run(c,4,8)
assert a==v and all(x['used'] and math.isfinite(x['loss']) for x in a)
(q/'smoke.json').write_text(json.dumps(dict(seed=seed,equal=True,steps=a),indent=2))
print('8 vs 4+4 equal',sum(x['used'] for x in a),a[-1]['weight_sha256'])
