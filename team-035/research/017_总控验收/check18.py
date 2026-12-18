from pathlib import Path as P
import json,hashlib,subprocess,sys,os,math
os.chdir(P(__file__).resolve().parent)
for k,v in json.loads(P('hashes.json').read_text()).items():
 if hashlib.sha256(P(k).read_bytes()).hexdigest()!=v:raise ValueError(k)
if sys.argv[1:]==['--verify']:print('verified');sys.exit(0)
import torch
if sys.argv[1:]==['--cpu-test']:device='cpu'
elif sys.argv[1:]==['--cuda']:
 if not torch.cuda.is_available():sys.exit('CUDA unavailable, abort')
 device='cuda';print(torch.cuda.get_device_name(0),torch.version.cuda,flush=True)
else:sys.exit('choose --verify, --cpu-test or --cuda')
out=P('test_'+device)
out.mkdir()
def run(tag,n,*extra):
 subprocess.run([sys.executable,'trainer/train.py','--device',device,'--manifest','manifest.jsonl','--out',str(out),'--run-id',tag,'--steps',str(n),'--rows-per-step','3',*extra],check=True,timeout=600)
run('first',20)
run('resume',21,'--resume',str(out/'first_s20.pt'))
run('continuous',21)
def log(t):return list(map(json.loads,(out/(t+'.jsonl')).read_text().splitlines()))
a,b,c=map(log,['first','resume','continuous'])
x=a[1:]+b[1:];y=c[1:]
if any(t[0]['device'].split(':')[0]!=device for t in (a,b,c)):raise ValueError('device')
for seq in [x,y]:
 if [r['step'] for r in seq]!=list(range(1,22)) or not all(math.isfinite(r['loss']) and math.isfinite(r['grad_norm']) for r in seq) or len(set(r['weight_sha256'] for r in seq))!=21:raise ValueError('invalid steps')
if [r['sample_sha256'] for r in x]!=[r['sample_sha256'] for r in y]:raise ValueError('resume samples')
result=dict(device=device,torch=str(torch.__version__),same_weights=x[-1]['weight_sha256']==y[-1]['weight_sha256'],loss_delta=abs(x[-1]['loss']-y[-1]['loss']),same_samples=True)
print(result)
(out/'result.json').write_text(json.dumps(result))
if not result['same_weights']:sys.exit('review weight difference')
