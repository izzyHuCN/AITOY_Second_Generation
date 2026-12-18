"""Serial local runner for ZCode-A. No arguments = inspect only."""
from review import *
import subprocess,sys,os,time
work=d/'025/ZCode-A'
src=q/'runner/train_fast.py'
jobs=[(s,n) for n in (1401,1402) for s in ['S04','S01','S02','S03'] if (s,n)!=('S04',1401)]
def checkreg(file):
 rows=read(file)
 orig={(x['set'],x['pcm_sha256']):x for x in rows if x['kind']=='orig'}
 assert len(orig)==214==sum(x['kind']=='orig' for x in rows)
 assert collections.Counter(k[0] for k in orig)==dict(oos50=50,public100=100,user_orig=23,user_para=41)
 return {g:sum(x['new']=='confirm' for (t,k),x in orig.items() if t==g) for g in ['oos50','public100']}
def execute(file,args):
 subprocess.run([sys.executable,'-B','-I',str(file),*map(str,args)],cwd=work,check=True)
def run(s,n):
 tag=f'C250_{s}_{n}'
 end=work/f'TRAIN24_{tag}.json'
 log=work/'logs'/f'{tag}.jsonl'
 if not end.exists():
  if log.exists():raise RuntimeError('Partial training detected, preserve files and audit before restarting '+tag)
  execute(work/'train_fast.py',['--speaker',s,'--seed',n,'--steps',400,'--width','c250k','--run-id',tag])
 history=logs(log)
 assert len(history)==401 and history[0]['params']==250461
 old=logs(d/(f'020/Codex/cached/redo/p{n}.jsonl' if s=='S04' else f'022/ZCode-A/logs/{s}_{n}.jsonl'))
 assert len(old)==401
 for a,b in zip(history[1:],old[1:]):
  assert [x['pcm_sha256'] for x in a['ordered_samples']]==[x['pcm_sha256'] for x in b['ordered_samples']]
 for step,group,suffix in [(400,s,''),(200,s,'_200'),(400,'regression','_r24')]:
  ck=work/'runs'/f'{tag}_s{step}.pt'
  file=work/f'EVAL23_{tag}{suffix}.csv'
  if not file.with_suffix('.json').exists():
   execute(work/'eval24.py',['--ckpt',ck,'--model',tag+suffix,'--set',group,'--step',step])
  meta=json.loads(file.with_suffix('.json').read_text(encoding='utf-8-sig'))
  assert meta['weight_sha256']==history[step]['weight_sha256']
  if group=='regression':print(tag,checkreg(file),flush=True)
  else:
   rows=read(file);orig=[x for x in rows if x['kind']=='orig']
   assert len(orig)==len({x['pcm_sha256'] for x in orig})==200
   assert {x['pcm_sha256'] for x in orig if x['peak04']=='1'}=={x['pcm_sha256'] for x in rows if x['kind']=='peak04_wide'}
  print('verified',file.name,flush=True)
if __name__=='__main__':
 assert sys.flags.optimize==0
 for p in [z/'EVAL24_C250_S04_1401_r24.csv',z/'EVAL24_022F_S04_1401_r24.csv']:print(p.name,checkreg(p))
 print('pending plan',jobs,flush=True)
 if sys.argv[1:]==['--run']:
  work.mkdir(parents=True,exist_ok=True);(work/'logs').mkdir(exist_ok=True)
  lock=work/'serial.lock'
  with lock.open('x') as f:f.write(str(os.getpid()))
  try:
   for p in [src,src.with_name('CONFIG_024.json'),z/'eval24.py']:
    target=work/p.name
    if not target.exists():target.write_bytes(p.read_bytes())
    assert sha(p)==sha(target)
   for s,n in jobs:run(s,n)
  finally:lock.unlink()
