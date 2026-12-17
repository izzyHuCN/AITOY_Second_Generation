from pathlib import Path as P
import csv,sys,zipfile,io,wave,numpy as np
q=P(__file__).resolve().parent
D=q.parent;A=D/'018/ZCode-A'
sys.path.insert(0,str(D/'zcode-analysis-011'))
from adapter11 import FrozenAdapter,torch,P7
torch.set_num_threads(1)
ad=FrozenAdapter();ad.model,_=P7.load_ctc(A/'runs/final2_p1401_s200.pt',ad.device)
r=next(x for x in csv.DictReader((D/'018_录音预审/dev.csv').open(encoding='utf-8-sig')) if x['id']=='V0306')
with zipfile.ZipFile('<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12/录音.zip') as z:
 with zipfile.ZipFile(io.BytesIO(z.read(next(x for x in z.namelist() if x.endswith('S04.zip'))))) as a:
  with wave.open(io.BytesIO(a.read(r['file']))) as w:pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').copy()
feat=P7.process(pcm,ad.pipe)['feat']
cache=torch.tensor(np.load(A/'data/eval_feat'/(r['pcm_sha256']+'__06ba6c1b4ce7c054.npz'))['f']).float()
assert torch.equal(cache,feat.half().float())
P7.read_wav=lambda path:pcm
for x in [feat,cache]:
 P7.process=lambda raw,cfg:dict(feat=x,trim=[0,len(pcm)])
 z=ad.transcribe('local',topk=3)
 print(z['ranked'][0]['tid'],z['decision'],z['margin'],z['spf'])
