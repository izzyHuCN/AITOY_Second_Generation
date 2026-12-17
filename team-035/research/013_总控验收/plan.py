"""Offline paired plan. Never upload personal waveforms or derived features."""
from pathlib import Path
import json,csv,random,collections,hashlib
O=Path(__file__).resolve().parent
D=O.parent
A=D/'013/ZCode-A/trainpkg_v3'
def lines(p):return [json.loads(l) for l in Path(p).read_text(encoding='utf-8-sig').splitlines()]
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
s={r['id']:r for r in json.loads((A/'datasets/dataset_lock.json').read_text(encoding='utf8'))['sources']}
def load(k):
 p=Path(s[k]['path'])
 assert hashlib.sha256(p.read_bytes()).hexdigest()==s[k]['sha256']
 return lines(p)
bad={r['sha256'] for r in read(D/'012R_总控复核/004_复核隔离.csv')}
iso={r['wav_sha256'] for r in read(D/'012R_跨批隔离清单.csv')}
assert len(bad)==1207 and len(iso)==158
print('unfiltered train overlaps',[(k,sum(r.get('sha256_wav16_file',r.get('sha256')) in iso for r in load(k) if r['split']=='train')) for k in ['h_a_public','public_real_009']])
assert not any(r.get('usage')=='train' and r.get('voice_split')=='train' for r in load('z_c_synth'))
old={r['item_id']:r for r in load('target_real_008') if r['role']=='adapt'}
new={r['v_id']:r for r in load('h_d_live_200')}
sp=json.loads((A/'datasets/split_200.json').read_text(encoding='utf8'))
train={r['v_id'] for r in sp['train160']};dev={r['v_id'] for r in sp['dev40']}
assert len(old)==902 and len(train)==160 and len(dev)==40 and not train&dev and train|dev==set(new) and set(new)<=set(old)
synth=[r['id'] for r in load('synth_004') if r['kind']=='positive' and r['sha256'] not in bad and r['id'].split('__')[0] in old]
assert len(set(synth))==len(synth)>1600
for seed in (1401,1402):
 rng=random.Random(seed);base=[]
 while len(base)<1800:base.extend(rng.sample(sorted(old),len(old)))
 syn=rng.sample(sorted(synth),1600)
 order=[]
 for epoch in range(5):
  strata=[]
  for st in sorted({new[i]['stratum'] for i in train}):
   group=sorted(i for i in train if new[i]['stratum']==st)
   assert len(group)==40
   rng.shuffle(group);strata.append(group)
  order.extend(zip(*strata))
 assert len(order)==200 and collections.Counter(i for step in order for i in step)=={i:5 for i in train}
 with (O/f'paired_{seed}.jsonl').open('w',encoding='utf8') as f:
  for i,pair in enumerate(order):
   print(json.dumps(dict(step=i+1,old9=base[i*9:i*9+9],synth8=syn[i*8:i*8+8],pair4=pair)),file=f)
print('OK. 9 old + 8 synthetic + 4 paired per step. Control: old audio for pair4. Treatment: new audio for pair4.')
