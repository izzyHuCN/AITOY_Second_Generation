from pathlib import Path as P
import json,zipfile,hashlib
q=P(__file__).resolve().parent
sha=lambda x:hashlib.sha256(x).hexdigest()
src=(q.parent/'013/ZCode-D/017_pkg.zip').read_bytes()
assert sha(src)=='5e0d78e90bf7f394f1a52ec167dfa090128f8aebcd3e3a48786d3a3abec59b6c'
import io
with zipfile.ZipFile(io.BytesIO(src)) as z:
 data={k:z.read(k) for k in z.namelist() if k.startswith(('trainer/','data/')) or k in ['manifest.jsonl','PACKAGE.json']}
s=data['trainer/train.py'].decode()
s=s.replace('total.backward()', '''total.backward()
            if args.device=="cuda":
                if not logits.is_cuda or not total.is_cuda or not all(p.is_cuda and p.grad is not None and p.grad.is_cuda for p in model.parameters()):
                    raise RuntimeError("CUDA path missing")''')
s=s.replace('logits = model(x.to(args.device), lengths=lens)','x = x.to(args.device)\n            if x.device.type != args.device: raise RuntimeError("input device")\n            logits = model(x, lengths=lens)')
data['trainer/train.py']=s.encode()
data.pop('PACKAGE.json')
data['check18.py']=(q/'check18.py').read_bytes()
data['hashes.json']=json.dumps({k:sha(v) for k,v in data.items()},indent=2).encode()
with zipfile.ZipFile(q/'cuda18.zip','w') as z:
 for k,v in data.items():z.writestr(zipfile.ZipInfo(k),v)
print(sha((q/'cuda18.zip').read_bytes()))
