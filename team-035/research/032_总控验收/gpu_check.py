from pathlib import Path
import torch,sys,json,csv,hashlib,math,collections
q=Path(__file__).resolve().parent;d=q.parent;pkg=d/'031_总控验收/public31';b=d/'032/ZCode-B/results';run=b/'cloud/run'
sys.path.insert(0,str(pkg))
import frontend,model_x1
torch.set_num_threads(1)
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig')))
data={x['sample_id']:x for x in read(pkg/'manifest.csv')}
tr={x['sample_id'] for x in read(run/'manifest_train500.csv')}
val=set(data)-tr
assert len(tr)==2480 and len(val)==440 and val==set(json.loads((b/'PUBLIC31_SPLIT.json').read_text())['val_sample_ids'])
speakers=lambda ids:{data[i]['speaker'] for i in ids}
assert not speakers(tr)&speakers(val)
steps=[json.loads(l) for l in (run/'p500.jsonl').read_text().splitlines()][1:]
assert [x['step'] for x in steps]==list(range(1,501)) and all(math.isfinite(x['loss']+x['grad_norm']) for x in steps)
ids=[s for x in steps for s in x['sample_ids']]
assert set(ids)<=tr
ck=torch.load(run/'p500.pt',map_location='cpu',weights_only=True)
assert ck['step']==500 and ck['manifest_sha256']==hashlib.sha256((run/'manifest_train500.csv').read_bytes()).hexdigest()
model=model_x1.CTCNet();model.load_state_dict(ck['model']);model.eval()
cfg=json.loads((pkg/'pipeline.json').read_text())
hist=collections.Counter();blank=0;valid=0;target=0;loss=0
with torch.inference_mode():
 for i in sorted(val):
  r=data[i];x=torch.as_tensor(frontend.process(frontend.read_wav(pkg/r['audio_relpath']),cfg)['feat'])
  lab=frontend.encode(frontend.normalize(r['text']))
  if not lab or frontend.conv_len(len(x))<len(lab)+frontend.label_repeats(lab):continue
  lp=model(x.T[None],lengths=[len(x)])[0].log_softmax(-1)
  loss+=float(torch.nn.functional.ctc_loss(lp[:,None],torch.tensor(lab),[len(lp)],[len(lab)],reduction='sum'))
  seq=lp.argmax(1);hist.update(seq.tolist());valid+=1;target+=len(lab);blank+=int((seq==0).all())
result=dict(train_speakers=len(speakers(tr)),val_speakers=len(speakers(val)),used=len(ids),unique_train=len(set(ids)),seen_speakers=len(speakers(ids)),valid=valid,all_blank=blank,frames=dict(hist),loss_per_char=loss/target)
print(result);(q/'gpu_check.json').write_text(json.dumps(result,indent=2))
