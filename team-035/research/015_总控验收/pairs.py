from pathlib import Path as P
import csv,json,collections,os,hashlib
os.chdir(P(__file__).resolve().parents[1])
h=P('015/ZCode-A/trainpkg_v5')
read=lambda p:list(csv.DictReader(open(p,encoding='utf-8-sig')))
aud=read('015_总控验收/audit.csv')
for m in ['t1401','t1402','c1401','c1402','X1']:
 ev=read(h/('EVAL5_'+('x1' if m=='X1' else m+'_v5')+'.csv'))
 ref={(r['set'],r['id']):r for r in ev}
 rs=[r for r in aud if r['model']==m]
 print(m,len(rs),sum(ref[dict(dev40='diag40',first011='f011',dev98='hist98')[r['set']],r['id']]['top1_tid']!=r['top'] for r in rs),[sum(int(x['equiv']) for x in rs if x['set']==s) for s in ['dev40','first011','dev98']])
 if m=='X1':continue
 log=list(map(json.loads,open(h/('logs/'+m+'_v5.jsonl'),encoding='utf8')))
 steps=[x for x in log if x['event']=='step']
 assert [x['step'] for x in steps]==list(range(1,201))
 samples=[x for l in steps for x in l['ordered_samples']]
 a={x['pcm_sha256'] for x in samples}
 print(collections.Counter(x['kind'] for x in samples),collections.Counter(x['set'] for x in ev if x['pcm_sha256'] in a),len(a),len(set(x['pcm_sha256'] for x in samples if 'pair' in x['kind'])))
 print('sha',hashlib.sha256((h/'runs'/(m+'_v5_s200.pt')).read_bytes()).hexdigest()[:10],ev[0]['weight_sha256'][:10],steps[-1]['weight_sha256'][:10])
