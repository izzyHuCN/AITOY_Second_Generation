# -*- coding: utf-8 -*-
import sys, os, json, time, subprocess, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
CHOSEN = [('1','13'),('1','20'),('1','57'),('2','8'),('2','17'),('2','45'),('2','48'),('2','49'),('2','57'),('2','58'),('2','70')]
meta = {}
for i, fn in ((1,'ms_lr_train_clean_360.json'),(2,'ms_lr_train_other_500.json')):
    z = C.read_json(os.path.join(C.META, fn))
    for f in z['Data']['Files']:
        nm = os.path.basename(f['Path']); sh = str(int(nm.split('-')[-3]))
        meta[(str(i), sh)] = f
def sha_file(p):
    h = hashlib.sha256()
    with open(p,'rb') as g:
        for b in iter(lambda: g.read(1<<20), b''): h.update(b)
    return h.hexdigest()
dest_dir = os.path.join(C.WORK, 'libsrc')
os.makedirs(dest_dir, exist_ok=True)
logp = os.path.join(C.WORK, 'libsrc_downloads.jsonl')
done = {}
if os.path.exists(logp):
    for line in open(logp, encoding='utf-8'):
        if line.strip():
            q = json.loads(line); done[q['file']] = q
total_expected = sum(int(meta[k]['Size']) for k in CHOSEN)
print('shards', len(CHOSEN), 'expected bytes', total_expected, 'GiB', round(total_expected/2**30,3), flush=True)
new_bytes = 0
for k in CHOSEN:
    f = meta[k]; src = f['Path']; size = int(f['Size']); want = f['Sha256']
    name = os.path.basename(src); final = os.path.join(dest_dir, name); part = final + '.part'
    url = 'https://www.modelscope.cn/datasets/pengzhendong/libritts_r/resolve/master/' + src
    if os.path.exists(final) and os.path.getsize(final) == size and sha_file(final) == want:
        print('cached', name, size, flush=True)
        if name not in done:
            rec = dict(key=list(k), file=name, path=src, url=url, bytes=size, sha256=want, status='cached_verified', ts=time.time())
            open(logp,'a',encoding='utf-8').write(json.dumps(rec, ensure_ascii=False)+'\n'); done[name]=rec
        continue
    if os.path.exists(final): os.remove(final)
    t0 = time.time(); tries = 0
    while True:
        tries += 1
        rc = subprocess.run(['curl.exe','-fsSL','--retry','2','--retry-delay','2','--connect-timeout','20','--max-time','1200','-C','-','-o',part,url]).returncode
        if rc == 0 and os.path.exists(part) and os.path.getsize(part) == size: break
        print('retry', name, 'rc', rc, 'have', os.path.getsize(part) if os.path.exists(part) else -1, flush=True)
        if tries >= 4: raise SystemExit('download failed ' + name)
        time.sleep(2)
    got = sha_file(part)
    if got != want: raise SystemExit('sha mismatch ' + name)
    os.replace(part, final)
    new_bytes += size
    rec = dict(key=list(k), file=name, path=src, url=url, bytes=size, sha256=want, status='downloaded', ts=time.time(), seconds=round(time.time()-t0,1))
    open(logp,'a',encoding='utf-8').write(json.dumps(rec, ensure_ascii=False)+'\n'); done[name]=rec
    print('ok', name, size, 'total_new', new_bytes, 'sec', round(time.time()-t0,1), flush=True)
print('ALL DONE', len(CHOSEN), 'new_bytes', new_bytes, flush=True)