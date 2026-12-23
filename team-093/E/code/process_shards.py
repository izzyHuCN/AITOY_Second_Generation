# -*- coding: utf-8 -*-
import sys, os, io, json, re, wave, collections, hashlib, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
D0 = C.D0
import qc_local as Q
sys.path.insert(0, os.path.join(D0, '039', 'gpu', 'libs'))
import pyarrow.parquet as pq
CHOSEN = [('1','13'),('1','20'),('1','57'),('2','8'),('2','17'),('2','45'),('2','48'),('2','49'),('2','57'),('2','58'),('2','70')]
sel = set(CHOSEN)
# locks and eval sets
held, block, aud, prev, people_hist = C.get_locks(); C.reset_temp()
q7000 = C.rows(os.path.join(D0, '092', 'content', 'combined.csv'))
qtexts = {C.canon(r['question']) for r in q7000}
if os.path.exists(os.path.join(D0, '091', 'content', 'combined.csv')):
    qtexts |= {C.canon(r['question']) for r in C.rows(os.path.join(D0, '091', 'content', 'combined.csv'))}
man92 = C.rows(os.path.join(D0, '092', 'short', 'manifest.csv'))
m92txt = {C.canon(r['text']) for r in man92}; m92sha = {r['sha'] for r in man92}; m92pcm = {r['pcm'] for r in man92}
Y = os.path.join(D0, '091', 'asr')
oldnew = C.rows(os.path.join(Y, 'old.csv')) + C.rows(os.path.join(Y, 'new.csv'))
oldtxt = {C.canon(r['text']) for r in oldnew}; oldsha = {r['sha'] for r in oldnew}; oldpcm = {r['pcm'] for r in oldnew}
ev91 = C.read_json(os.path.join(Y, 'eval.json'))['samples']
evpcms = {r['pcm'] for r in ev91}; evtxt = {C.canon(r['ref']) for r in ev91}; evspk = set()
for pool in ('ext','dev'):
    for mode in ('normal','weak_noise'):
        for line in open(os.path.join(D0,'090','asr',f'pairs_{pool}_{mode}.jsonl'),encoding='utf-8'):
            if line.strip():
                z = json.loads(line); evpcms.add(z['pcm']); evtxt.add(C.canon(z['ref'])); evspk.add(z['speaker'])
ex = C.rows(os.path.join(C.WORK, 'filtered_split.csv'))
exsha = {r['sha'] for r in ex}; expcm = {r['pcm'] for r in ex}; extxt = {C.canon(r['text']) for r in ex}
# sizes/meta
meta = {}
for i, fn in ((1,'ms_lr_train_clean_360.json'),(2,'ms_lr_train_other_500.json')):
    z = C.read_json(os.path.join(C.META, fn))
    for f in z['Data']['Files']:
        nm = os.path.basename(f['Path']); sh = str(int(nm.split('-')[-3]))
        meta[(str(i), sh)] = f
plan = [r for r in C.rows(os.path.join(C.WORK, 'lib_unused_e_text_pass.csv')) if (str(r['split']), str(r['shard'])) in sel]
print('plan rows', len(plan), 'shards', len(CHOSEN), flush=True)
plan_by = collections.defaultdict(dict)
for r in plan: plan_by[(str(r['split']), str(r['shard']))][r['path']] = r
out = []; excluded = []; reasons = collections.Counter(); batch_seen_sha=set(); batch_seen_pcm=set(); batch_seen_txt=set()
for (i, sh) in CHOSEN:
    f = meta[(i, sh)]; name = os.path.basename(f['Path']); p = os.path.join(C.WORK, 'libsrc', name)
    assert os.path.exists(p), p
    assert os.path.getsize(p) == int(f['Size']) and C.sha_file(p) == f['Sha256'], name
    pmap = plan_by[(i, sh)]
    print('open', name, 'plan', len(pmap), flush=True)
    pf = pq.ParquetFile(p); found = 0; t0 = time.time()
    for batch in pf.iter_batches(batch_size=64, columns=['id','text_normalized','text_original','audio','speaker_id'], use_threads=False):
        for r in batch.to_pylist():
            key = r['id'] + '.wav'
            if key not in pmap: continue
            q = pmap[key]; found += 1
            spk = q['speaker']; text = q['text']; raw = q['raw']; toks = [int(x) for x in q['tokens'].split()]
            def reject(why):
                excluded.append(dict(split=i, shard=sh, path=key, speaker=spk, raw=raw, text=text, reason=why))
                reasons[why] += 1
            if r['text_normalized'] != raw or C.norm(r['text_original']) != text or ('librispeech:' + str(r['speaker_id'])) != spk:
                reject('meta_mismatch'); continue
            b = r['audio']['bytes']
            try:
                with wave.open(io.BytesIO(b)) as w:
                    assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 24000)
                    assert len(w.readframes(w.getnframes())) == w.getnframes() * 2
                y = Q.pcm_libritts(b)
            except Exception as e:
                reject('decode_' + type(e).__name__); continue
            sh_sha = C.sha_bytes(b); pcm = C.sha_bytes(y.tobytes()); n = len(y); sec = n / 16000.0
            if spk in held['speaker'] or C.sha_bytes(spk.encode())[:10] in evspk: reject('held_speaker'); continue
            if sh_sha in held['sha'] or sh_sha in oldsha or sh_sha in m92sha or sh_sha in exsha: reject('held_or_used_sha'); continue
            if pcm in held['pcm'] or pcm in oldpcm or pcm in m92pcm or pcm in expcm or pcm in evpcms: reject('held_or_used_pcm'); continue
            cs = C.canon(text)
            if cs in held['text'] or cs in oldtxt or cs in m92txt or cs in extxt or cs in qtexts or cs in evtxt: reject('held_or_used_text'); continue
            if sh_sha in batch_seen_sha or pcm in batch_seen_pcm or cs in batch_seen_txt: reject('intra_dup'); continue
            if n <= 320: reject('tiny'); continue
            if not (0.48 <= sec <= 5.5): reject('duration'); continue
            if not (3 < len(C.canon(text)) / sec < 23): reject('rate'); continue
            v = y.astype(float) / 32768.0; rms = float(__import__('numpy').sqrt(__import__('numpy').mean(v * v))); peak = float(__import__('numpy').abs(v).max())
            frames = __import__('numpy').sqrt(__import__('numpy').mean(v[:n // 320 * 320].reshape(-1, 320) ** 2, axis=1))
            active = float((frames > max(.0015, .15 * rms)).mean()); edge = float(max(frames[0], frames[-1]) / rms) if rms > 0 else 99.0
            if rms < .003 or peak >= .999: reject('power'); continue
            if active < .35: reject('activity'); continue
            if edge > .6: reject('edge'); continue
            if len(toks) + sum(a == b for a, b in zip(toks, toks[1:])) > (n // 160 + 8) // 8: reject('ctc'); continue
            batch_seen_sha.add(sh_sha); batch_seen_pcm.add(pcm); batch_seen_txt.add(cs)
            # save raw wav only for accepted
            os.makedirs(C.AUDIO_DIR, exist_ok=True)
            open(os.path.join(C.AUDIO_DIR, key), 'wb').write(b)
            out.append(dict(src='libnew', speaker=spk, raw=raw, text=text, words=len(text.split()), rule=q['rule'], tokens=q['tokens'], tags=q['tags'], target=q['target'], path=key, origin=f'lib_{i}_{int(sh)}', source='LibriTTS-R', license='CC-BY-4.0', license_url='https://creativecommons.org/licenses/by/4.0/', sha=sh_sha, pcm=pcm, samples=n, rms=round(rms, 6), seconds=round(sec, 4), peak=round(peak, 6), active=round(active, 4), edge=round(edge, 4), split_i=i, shard=sh, unseen091=int(spk not in prev), new_id=int(spk not in people_hist), row_count=found))
        # end batch
    print('done', name, 'matched', found, '/', len(pmap), 'accepted_total', len(out), 'sec', round(time.time()-t0,1), flush=True)
    if found != len(pmap):
        missing = sorted(set(pmap) - {r['path'] for r in out} - {r['path'] for r in excluded if r['shard']==sh})
        print('WARN missing', len(missing), missing[:5], flush=True)
# strip row_count
for r in out: r.pop('row_count', None)
C.save_csv(os.path.join(C.WORK, 'new_candidates.csv'), out)
C.save_csv(os.path.join(C.WORK, 'new_excluded.csv'), excluded)
C.dump_json(os.path.join(C.WORK, 'new_summary.json'), dict(plan=len(plan), accepted=len(out), excluded=len(excluded), reasons=dict(reasons), speakers=len({r['speaker'] for r in out}), sources=dict(collections.Counter(r['origin'] for r in out))))
print('SUMMARY accepted', len(out), 'excluded', len(excluded), 'reasons', dict(reasons.most_common(20)), 'speakers', len({r['speaker'] for r in out}))