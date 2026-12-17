from verify31 import *
import sys,subprocess,tarfile
pkg=q/'public31'
with tarfile.open(q/'public31.tar.gz') as tar:
 names=set()
 for m in tar:
  assert m.isfile() and m.name.startswith('public31/') and '..' not in m.name and m.name not in names
  names.add(m.name)
  assert tar.extractfile(m).read()==(q/m.name).read_bytes()
 assert len(names)==2926
print('tar ok',flush=True)
def run(name,n,device='cpu',resume=False):
 dest=q/(name+'.pt')
 args=[sys.executable,'-B','-I',str(pkg/'public_train.py'),'--device',device,'--out',str(dest),'--steps',str(n)]
 if resume:args+=['--resume',str(dest)]
 p=subprocess.run(args,capture_output=True,text=True)
 print(p.returncode,p.stdout[-170:],p.stderr[-350:],flush=True)
 if device=='cuda':assert p.returncode==6 and 'CUDA_UNAVAILABLE' in p.stdout;return
 assert p.returncode==0
 return json.loads(p.stdout.splitlines()[-1])['final_weight_sha256']
run('gpu_guard',1,'cuda')
a=run('continuous',8);run('resume',4);b=run('resume',8,resume=True)
assert a==b
(q/'public_check.json').write_text(json.dumps(dict(members=len(names),weights_equal=True,sha=a,cpu_only=True,refuse_fallback=True),indent=2))
