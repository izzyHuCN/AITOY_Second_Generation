from pathlib import Path
import tarfile,hashlib,shutil,subprocess,sys,json,torch
q=Path(__file__).resolve().parent;d=q.parent;old=d/'031_总控验收/public31';dest=q/'public33'
dest.mkdir(exist_ok=True)
def change(txt,a,b):
 assert txt.count(a)==1,a
 return txt.replace(a,b)
for n in ['model_x1.py','pipeline.json','ATTRIBUTION.md','manifest.csv']:shutil.copyfile(old/n,dest/n)
src=(old/'frontend.py').read_text(encoding='utf8')
i=src.index('def conv_len(n):');j=src.index('    return n',i)+len('    return n')
src=src[:i]+"""def conv_len(n):
    # X1 strides are 2,1. Kept for external evaluation compatibility.
    return (n+1)//2"""+src[j:]
(dest/'frontend.py').write_text(src,encoding='utf8')
s=(old/'public_train.py').read_text(encoding='utf8')
for a,b in [('pure_public_030_v1','pure_public_033_x1_full'),('FORMAT_VERSION = 1','FORMAT_VERSION = 2'),('frontend.conv_len(int(feat.shape[0]))','net.conv_len(int(feat.shape[0]))'),('L = frontend.conv_len(it[4])','L = net.conv_len(it[4])\n                if L != frontend.conv_len(it[4]): raise RuntimeError("inconsistent CTC length")'),('            total = 0.0','            if logits.size(1)!=net.conv_len(max(lens)): raise RuntimeError("time dimension mismatch")\n            total = 0.0'),('030 ZCode-A package','033 X1 full-frame package')]:s=change(s,a,b)
(dest/'public_train.py').write_text(s,encoding='utf8')
v=(d/'032/ZCode-B/scripts/cloud_valid_eval.py').read_text(encoding='utf8')
v=change(v,'L = frontend.conv_len(lens[j])','L = model.conv_len(lens[j])\n                    if L!=frontend.conv_len(lens[j]) or logits.size(1)!=model.conv_len(max(lens)): raise RuntimeError("CTC length mismatch")')
v=change(v,'total_loss += 0.0','raise RuntimeError("nonfinite CTC loss")')
v=change(v,'trained = model_x1.CTCNet','if ck.get("package_marker") != "pure_public_033_x1_full" or ck["manifest_sha256"]!=sha_file(here/"train.csv"): raise RuntimeError("Invalid checkpoint or manifest")\n        trained = model_x1.CTCNet')
v=change(v,'        edits = 0','        with_letters = 0\n        edits = 0')
v=change(v,'                    out = []','                    with_letters += int(any(token>=3 for token in ids))\n                    out = []')
v=change(v,'"feasible_rows": n','"with_letters": with_letters, "feasible_rows": n')
(dest/'eval33.py').write_text(v,encoding='utf8')
srcsplit=json.loads((d/'032/ZCode-B/results/PUBLIC31_SPLIT.json').read_text(encoding='utf8'))
(dest/'split.json').write_text(json.dumps({k:srcsplit[k] for k in ['train_sample_ids','val_sample_ids','train_rows','val_rows']}),encoding='utf8')
shutil.copyfile(d/'032/ZCode-B/results/cloud/run/manifest_train500.csv',dest/'train.csv')
sys.path.insert(0,str(dest))
import model_x1,frontend
torch.set_num_threads(1)
model=model_x1.CTCNet()
assert model.config()['strides']==[2,1]
for n in range(1,2001):assert model.conv_len(n)==frontend.conv_len(n)
for n in [1,2,3,49,50,51,101,201,301,601,1601]:
 with torch.no_grad():assert model(torch.zeros(1,40,n),lengths=[n]).shape[1]==frontend.conv_len(n)
print('lengths ok',flush=True)
import csv
rows=list(csv.DictReader((dest/'manifest.csv').open(encoding='utf-8-sig')))
assert len(rows)==2920
(dest/'data').mkdir(exist_ok=True)
for x in rows:
 p=Path(x['audio_relpath'])
 assert p.parent==Path('data') and p.name==x['sample_id']+'.wav'
 b=(old/p).read_bytes()
 assert hashlib.sha256(b).hexdigest()==x['file_sha256']
 if not (dest/p).exists():(dest/p).write_bytes(b)
 else:assert (dest/p).read_bytes()==b
def run(args,rc=0):
 p=subprocess.run([sys.executable,'-B','-I','-X','utf8']+args,cwd=dest,capture_output=True,encoding='utf-8',errors='replace')
 print(p.returncode,p.stdout[-120:],p.stderr[-500:],flush=True)
 assert p.returncode==rc
 return p.stdout
def test(n,name,extra=[],rc=0):
 return run(['public_train.py','--device','cpu','--manifest','train.csv','--steps',str(n),'--out',str(q/name)]+extra,rc)
a=test(8,'first.pt');test(4,'second.pt');b=test(8,'second.pt',['--resume',str(q/'second.pt')])
get=lambda s:json.loads(s.splitlines()[-1])['final_weight_sha256']
assert get(a)==get(b)
test(8,'reject.pt',['--resume',str(d/'032/ZCode-B/results/cloud/run/p500.pt')],4)
run(['eval33.py','eval','--manifest','manifest.csv','--split','split.json','--ckpt',str(q/'first.pt'),'--out',str(q/'eval33_test.json'),'--device','cpu'])
(q/'passed.json').write_text(json.dumps(dict(cpu_8eq44=get(a),lengths=2000,shape_tests=11,old_rejected=True)))
files=['public_train.py','eval33.py','frontend.py','model_x1.py','pipeline.json','split.json','ATTRIBUTION.md','manifest.csv','train.csv']+[x['audio_relpath'] for x in rows]
with tarfile.open(q/'public33.tar','w') as t:
 for f in files:t.add(dest/f,arcname='public33/'+f,recursive=False)
with tarfile.open(q/'public33.tar') as t:
 assert t.getnames()==['public33/'+f for f in files]
 for x in t:
  assert x.isfile() and t.extractfile(x).read()==(q/x.name).read_bytes()
print('archive OK')
