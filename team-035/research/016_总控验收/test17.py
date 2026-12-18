import sys,subprocess,csv,json,shutil,tempfile,hashlib
from pathlib import Path as P
q=P(__file__).resolve().parent
d=q.parent
sys.path[:0]=[str(q/'trainer17'),str(d/'zcode-analysis-011')]
from adapter11 import P7,FrozenAdapter,torch
import common,frontend,train,ctc_model
ad=FrozenAdapter()
assert common.VOCAB==frontend.VOCAB
assert all(frontend.encode(r['英文说法'])==common.encode(r['英文说法']) for r in csv.DictReader((d.parent/'新版1000句审阅稿.csv').open(encoding='utf-8-sig')))
ids={r['actual_sha256'] for r in csv.DictReader((q/'public.csv').open(encoding='utf-8-sig')) if r['speech_type']=='read_sentence'}
a=[r for r in map(json.loads,(d/'013/ZCode-C/admission/CLOUD_OK.jsonl').open(encoding='utf8')) if r['sha256'] in ids][:24]
assert len(a)==24
with tempfile.TemporaryDirectory(dir=q) as tmp:
 t=P(tmp)
 for p in (q/'trainer17').glob('*.py'):shutil.copy(p,t/p.name)
 with (t/'m.jsonl').open('w',encoding='utf8') as f:
  for i,r in enumerate(a):
   wav=str(i)+'.wav';shutil.copyfile(r['audio_path'],t/wav)
   x=train.read_wav16(t/wav)
   assert torch.equal(P7.process(x,ad.pipe)['feat'],frontend.logmel(frontend.trim(x,frontend.CFG)[0]))
   print(json.dumps(dict(wav=wav,text=r['text'],sha256=r['sha256'])),file=f)
 def run(n,name,*extra):
  subprocess.run([sys.executable,'-X','utf8','train.py','--device','cpu','--manifest','m.jsonl','--run-id',name,'--steps',str(n),'--rows-per-step','3',*extra],cwd=t,check=True)
 run(20,'split');run(21,'split','--resume','runs/split_s20.pt');run(21,'full')
 def load(n):return torch.load(t/('runs/'+n+'_s21.pt'),weights_only=True,map_location='cpu')
 ck=load('split')
 assert ck['weight_sha256']==load('full')['weight_sha256']
 ad.model,_=P7.load_ctc(t/'runs/split_s21.pt',ad.device)
 z=ad.transcribe(str(t/'0.wav'),topk=3)
 assert len(z['ranked'])==3
 result=dict(rows=len(a),vocab=29,targets=1000,device='cpu',resumed_equals_continuous=True,weight_sha256=ck['weight_sha256'],loaded=True,ranked=len(z['ranked']),files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in t.glob('*.py')})
 (q/'test17.json').write_text(json.dumps(result,indent=2))
 print(result)
