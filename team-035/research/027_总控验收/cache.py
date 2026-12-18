from audit import *
root=r/'Harness-D'
out=q/'answer_preview';out.mkdir(exist_ok=True)
rows=[]
for x in read(root/'out/ANSWER_CACHE_ITEMS.csv'):
 p=root/x['wav_file']; assert sha(p)==x['wav_sha256']
 with wave.open(str(p)) as f:
  raw=f.readframes(f.getnframes());rate=f.getframerate()
  assert f.getnchannels()==1 and f.getsampwidth()==2 and rate==24000
 first=next(i for i in range(len(raw)//2) if raw[2*i:2*i+2]!=bytes(2))
 skip=max(0,first-round(rate*.060))
 assert not any(raw[:skip*2])
 target=out/p.name
 with wave.open(str(target),'wb') as w:
  w.setparams((1,2,rate,0,'NONE','not compressed'));w.writeframes(raw[skip*2:])
 with wave.open(str(target)) as f:assert bytes(skip*2)+f.readframes(f.getnframes())==raw
 rows.append(dict(id=x['answer_id'],removed_ms=skip/24,first_valid_ms=float(x['first_valid_ms'])-skip/24,output_sha=sha(target),original_sha=x['wav_sha256']))
dump('trim.csv',rows)
for k in ['removed_ms','first_valid_ms']:
 a=sorted(x[k] for x in rows);print(k,a[0],a[30],a[57],a[-1])
print(sum(p.stat().st_size for p in out.glob('*.wav')))
