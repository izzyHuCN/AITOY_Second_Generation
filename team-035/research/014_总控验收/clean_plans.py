from pathlib import Path
import random,json,csv,collections,hashlib
O=Path(__file__).resolve().parent
D=O.parent
def jl(p):return [json.loads(x) for x in (D/p).read_text(encoding='utf-8-sig').splitlines()]
def csvs(p):return csv.DictReader((D/p).open(encoding='utf-8-sig'))
ok={r['declared_sha256'] for r in jl('013/ZCode-C/hq/ZA_WHITELIST_SYNTH004.jsonl')}
bad={r['sha256'] for r in csvs('012R_总控复核/004_复核隔离.csv')}
texts={r['编号']:r['意图'] for r in csvs('../新版1000句审阅稿.csv')}
allowed={r['item_id'] for r in jl('zcode-training-010/BATCH_009_V2.jsonl') if r['role']=='adapt'}
pool=[r['id'] for r in jl('zcode-gpu-005/manifests/ctc_train.jsonl') if r['sha256'] in ok-bad and r['kind']=='positive' and r['id'].split('__')[0] in allowed]
v=lambda k:k.split('__')[0]
print('eligible',len(pool),len(set(map(v,pool))))
for seed in [1401,1402]:
 plan=jl(f'013_总控验收/paired_{seed}.jsonl')
 rng=random.Random(seed)
 keep={i for p in plan for i in p['synth8'] if i in pool}
 remaining=sorted(set(pool)-keep);rng.shuffle(remaining)
 seen=collections.Counter(v(i) for i in keep)
 changes=collections.Counter()
 for p in plan:
  for k,i in enumerate(p['synth8']):
   if i in keep:continue
   candidate=min(remaining,key=lambda r:(v(r)!=v(i),texts[v(i)]!=texts[v(r)],v(r) in map(v,p['synth8']),seen[v(r)]))
   changes['same_id' if v(i)==v(candidate) else 'same_intent' if texts[v(i)]==texts[v(candidate)] else 'other']+=1
   p['synth8'][k]=candidate;remaining.remove(candidate);seen[v(candidate)]+=1
 allids=[i for p in plan for i in p['synth8']]
 assert len(allids)==len(set(allids))==1600 and set(allids)<=set(pool)
 assert set(collections.Counter(i for p in plan for i in p['pair4']).values())=={5}
 f=O/f'clean_{seed}.jsonl'
 f.write_text(''.join(json.dumps(p)+'\n' for p in plan),encoding='utf8')
 print(seed,changes,len(seen),hashlib.sha256(f.read_bytes()).hexdigest())
