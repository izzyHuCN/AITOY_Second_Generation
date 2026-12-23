# -*- coding: utf-8 -*-
"""Isolation checks + deterministic speaker split into export(train) and local blind holdout."""
import sys, os, re, json, collections, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
import rules92 as R
D0 = C.D0
held, block, aud, prev, people_hist = C.get_locks(); C.reset_temp()

# load eval sets 090 pairs & 091 eval
eval_pcms = set(); eval_refs = set(); eval_speakers = set(); eval_keys = set()
Y = os.path.join(D0, '091', 'asr')
ev91 = C.read_json(os.path.join(Y, 'eval.json'))['samples']
for r in ev91:
    eval_pcms.add(r['pcm']); eval_refs.add(C.canon(r['ref']))
for pool in ('ext', 'dev'):
    for mode in ('normal', 'weak_noise'):
        p = os.path.join(D0, '090', 'asr', f'pairs_{pool}_{mode}.jsonl')
        for line in open(p, encoding='utf-8'):
            if not line.strip(): continue
            q = json.loads(line)
            eval_pcms.add(q['pcm']); eval_refs.add(C.canon(q['ref'])); eval_speakers.add(q['speaker']); eval_keys.add(q['key'])
print('090 pairs', len(eval_pcms), 'pcms', len(eval_refs), 'refs', len(eval_speakers), 'speaker hashes', len(eval_keys), 'keys')
# check speaker hash link to 068... manifests as 092 verify does
idx = ['068/data', '069/data', '072/data'] + [f'0{i}/train' for i in range(83, 88)]
known = set()
for d in idx:
    for q in C.rows(os.path.join(D0, d, 'manifest.csv')):
        if q.get('role') == 'dev':
            known.add(C.sha_bytes(q['speaker'].encode())[:10])
print('known dev hash prefixes', len(known), 'eval linked subset', len(eval_speakers & known))

rs = C.rows(os.path.join(C.WORK, 'qc_local.csv'))
print('qc pass input', len(rs))
man92 = C.rows(os.path.join(D0, '092', 'short', 'manifest.csv'))
man92_pcm = {r['pcm'] for r in man92}; man92_sha = {r['sha'] for r in man92}; man92_txt = {C.canon(r['text']) for r in man92}
old = C.rows(os.path.join(Y, 'old.csv')); new = C.rows(os.path.join(Y, 'new.csv'))
oldpcm = {r['pcm'] for r in old + new}; oldsha = {r['sha'] for r in old + new}; oldtxt = {C.canon(r['text']) for r in old + new}

# speaker hash prefixes for eval speakers: 090 pairs speaker field is digest? In 092 verify: held.add(q['speaker']) where q['speaker'] is 10 hex prefix of sha256(speaker.encode()).
# Build prefix map for our speakers
filtered = []; rej = collections.Counter()
seen_pcm = set(); seen_sha = set(); seen_txt = set()
for r in rs:
    sp = r['speaker']; cs = C.canon(r['text'])
    if sp in held['speaker']: rej['held_speaker'] += 1; continue
    pre = C.sha_bytes(sp.encode())[:10]
    if pre in eval_speakers: rej['eval_speaker_hash'] += 1; continue
    if r['sha'] in held['sha'] or r['sha'] in oldsha or r['sha'] in man92_sha: rej['held_or_used_sha'] += 1; continue
    if r['pcm'] in held['pcm'] or r['pcm'] in oldpcm or r['pcm'] in man92_pcm or r['pcm'] in eval_pcms: rej['held_or_used_pcm'] += 1; continue
    if cs in held['text'] or cs in oldtxt or cs in man92_txt or cs in eval_refs: rej['held_or_used_text'] += 1; continue
    if r['sha'] in seen_sha or r['pcm'] in seen_pcm or cs in seen_txt: rej['intra_dup'] += 1; continue
    seen_sha.add(r['sha']); seen_pcm.add(r['pcm']); seen_txt.add(cs)
    filtered.append(r)
print('filtered', len(filtered), 'rej', dict(rej))
sp_all = {r['speaker'] for r in filtered}
print('speakers', len(sp_all))
print('by src', collections.Counter(r['src'] for r in filtered), collections.Counter(r['source'] for r in filtered))
print('new_vs_hist', len(sp_all - people_hist), 'new_vs_091', len(sp_all - prev))
print('not in 092 speakers', len(sp_all - {r['speaker'] for r in man92}))
print('max per speaker', collections.Counter(r['speaker'] for r in filtered).most_common(10))

# deterministic speaker split: blind if sha256('E093blind|'+speaker) first byte < threshold -> ~12%
# Use 1/8 of speakers: prefix % 8 == 0? ensure balanced by source? simple hash % 8 == 0 => 12.5%
for r in filtered:
    h = C.sha_bytes(('E093blind|' + r['speaker']).encode())
    r['split'] = 'blind' if int(h[:8], 16) % 8 == 0 else 'train'
print('split', collections.Counter(r['split'] for r in filtered))
for sp in ('train', 'blind'):
    rr = [r for r in filtered if r['split'] == sp]
    print(sp, 'n', len(rr), 'speakers', len({r['speaker'] for r in rr}), 'minutes', round(sum(int(r['samples']) for r in rr) / 960000, 2), collections.Counter(r['source'] for r in rr))
# target coverage
TARGETS = ['happy','mad','sad','miss','hungry','not','no','never',"don't","didn't","can't","won't","isn't","aren't","wasn't","couldn't","wouldn't","shouldn't",'game','paper','class','food','toy','school','teacher','book','play','friend','friends','angry','sorry','tired','afraid','scared','lonely','worried','nervous','glad','excited','bored','sleep','want','feel','help','love','stop','please','correct','instead','wrong','again','together']
for sp in ('train', 'blind'):
    rr = [r for r in filtered if r['split'] == sp]
    print('target coverage', sp)
    for w in TARGETS:
        rc = [r for r in rr if w in r['text'].split()]
        if rc: print('  ', w, len(rc), 'speakers', len({r['speaker'] for r in rc}))
C.save_csv(os.path.join(C.WORK, 'filtered_split.csv'), filtered)
C.dump_json(os.path.join(C.WORK, 'eval_sets_summary.json'), dict(pcms=len(eval_pcms), refs=len(eval_refs), speakers=len(eval_speakers), keys=len(eval_keys)))
