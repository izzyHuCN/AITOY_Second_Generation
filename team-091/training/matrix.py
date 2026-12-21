"""Run the matched budget matrix sequentially, without any network calls."""
import argparse,sys,subprocess,json,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--device',choices=['cpu','cuda'],required=True)
ap.add_argument('--smoke',action='store_true')
a=ap.parse_args()
steps,batch=(4,4) if a.smoke else (480,16)
tag='smoke'if a.smoke else 'exp'
for f,h in json.loads((p/'hashes.json').read_bytes()).items():
    with (p/f).open('rb')as g:assert hashlib.file_digest(g,'sha256').hexdigest()==h
summary=[]
for seed in [9101,9102]:
    ref=None
    for arm in ['clean','aug']:
        name=f'{tag}_{seed}_{arm}'
        subprocess.run([sys.executable,'-B',str(p/'fit.py'),'--name',name,'--seed',str(seed),'--arm',arm,'--steps',str(steps),'--batch',str(batch),'--device',a.device],check=True)
        j=json.loads((p/name/'receipt.json').read_bytes())
        schedule=[r['indices']for r in j['log']]
        assert len(schedule)==steps and all(len(z)==batch for z in schedule)
        if ref is not None:assert schedule==ref
        ref=schedule
        count=sum(sum(r['augment'])for r in j['log'])
        assert (count>0)==(arm=='aug')
        summary.append(dict(name=name,sha=j['trial'],steps=steps,batch=batch,augmented=count,head_changes=j['head_weight_quant_changed'],parameters=j['parameters']))
(p/(tag+'.json')).write_text(json.dumps(summary,indent=2),'utf8')
