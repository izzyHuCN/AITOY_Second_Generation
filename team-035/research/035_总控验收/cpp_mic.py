from pilot import *
import struct,subprocess,copy
build=next(p for p in q.parents if p.name=='Second_Generation')/'build035_zd_ascii'
for step in [20000,40000]:
 model=load(step)
 blob=b'X1W1'+struct.pack('<III',1,14,0)+b''.join(x.detach().cpu().numpy().astype('<f4').tobytes() for x in model.state_dict().values())
 assert len(blob)==438532
 if step==20000:assert blob==(build/'weights/f20000_x1w1.bin').read_bytes()
 folder=q/str(step);folder.mkdir(exist_ok=True)
 (folder/'public.bin').write_bytes(blob)
 tests=[]
 if step==40000:
  ref={x['pcm']:x for x in read(r/'ZCode-B/results/REPLAY_035_ROWS.csv') if x['step']=='40000'}
  for x in [it for s in ['S01','S02','S03','S04'] for it in api.E27.human_items(s)]+api.E23.sets_regression():
   pcm=x['pcm'];key=hashlib.sha256(pcm.tobytes()).hexdigest();row=ref[key]
   tests.append((x['set'],x['id'],pcm,row['top'],row['action'],row['hit'] or '0',row['exact'] or '0'))
 for row in read(q/'mic_comparison.csv'):
  if row['source']!='board_mic':continue
  t=row['trial'];pcm=np.frombuffer(wav(mic/'audio'/f'{t}_1.wav'),dtype='<i2').copy()
  top=row['top'+str(step)]
  tests.append(('mic',t,pcm,top,row['act'+str(step)],row['ok'+str(step)],int(top==row['id'])))
 with torch.inference_mode(),(folder/'in.tsv').open('w',newline='') as f,(folder/'pcm.bin').open('wb') as p,(folder/'scores.bin').open('wb') as g:
  w=csv.writer(f,delimiter='\t');w.writerow('idx group id pcm_sha256 trim_samples frames logp_rows pcm_offset_samples pcm_samples logp_offset_floats logp_floats expected_top_id expected_top_global expected_hit expected_exact expected_action'.split())
  for i,(group,tid,pcm,top,act,hit,exact) in enumerate(tests):
   _,info=api.E23.recommend(pcm,c.cfg,c.P7);cfg=copy.deepcopy(c.cfg)
   if info.get('trigger') and info['peak']<.04:cfg['trim']['abs_floor_rms']=.005
   obj=c.P7.process(pcm,cfg);lo,hi=obj['trim'][:2];trim=pcm[lo:hi];lp=api.E27.forward(model,obj['feat']).numpy()
   w.writerow([i,group,tid,hashlib.sha256(pcm.tobytes()).hexdigest(),len(trim),obj['frames'],len(lp),p.tell()//2,len(trim),g.tell()//4,lp.size,top,names.index(top),hit,exact,act])
   p.write(trim.tobytes());g.write(lp.astype('<f4').tobytes())
 subprocess.run([str(q/'validate_exact.exe'),'public.bin','in.tsv','pcm.bin','scores.bin','result.json','cpp.csv'],cwd=folder,check=True)
 b=read(folder/'cpp.csv')
 assert len(b)==len(tests)
 for group in ['mic','other']:
  a=[x for x in b if (x['group']=='mic')==(group=='mic')]
  print(step,group,len(a),sum(x['top_match']=='1' for x in a),sha(folder/'public.bin'),flush=True)
