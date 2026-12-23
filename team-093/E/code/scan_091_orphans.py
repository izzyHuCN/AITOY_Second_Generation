# -*- coding: utf-8 -*-
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import rules92 as R
D0 = C.D0
held, block, aud, prev, people_hist = C.get_locks(); C.reset_temp()
q = C.rows(os.path.join(D0, '092', 'content', 'combined.csv'))
qtexts = {C.canon(r['question']) for r in q}
man92 = C.rows(os.path.join(D0, '092', 'short', 'manifest.csv'))
man92_txt = {C.canon(r['text']) for r in man92}
Y = os.path.join(D0, '091', 'asr')
old = C.rows(os.path.join(Y, 'old.csv')); new = C.rows(os.path.join(Y, 'new.csv'))
oldnames = {os.path.basename(r['path']) for r in old+new}
oldtxt = {C.canon(r['text']) for r in old+new}
oldsha = {r['sha'] for r in old+new}; oldpcm = {r['pcm'] for r in old+new}
pool = C.rows(os.path.join(Y, 'pool.csv'))
orph = [r for r in pool if r['path'] not in oldnames]
print('pool', len(pool), 'orphans', len(orph), 'speakers', len({r['speaker'] for r in orph}))
targets = ['happy','mad','sad','miss','hungry','not','no','never',"don't","didn't","can't","won't","isn't","aren't","wasn't","couldn't","wouldn't","shouldn't",'game','paper','class','food','toy','school','teacher']
sp = C.get_sp()
reasons = collections.Counter(); passed = []
for r in orph:
    raw = r['raw'].strip(); s_ = C.norm(raw); ws = s_.split(); cs = C.canon(s_)
    if not 2 <= len(ws) <= 5: reasons['len'] += 1; continue
    if r['speaker'] in held['speaker']: reasons['held_speaker'] += 1; continue
    if cs in held['text'] or cs in oldtxt or cs in man92_txt: reasons['held_text'] += 1; continue
    if cs in qtexts: reasons['q7000'] += 1; continue
    if set(ws) & block: reasons['block'] += 1; continue
    sb = R.sentence_basic(raw, held['text'])
    if not sb: reasons['format'] += 1; continue
    if sb != s_: reasons['normdiff'] += 1; continue
    rule = R.choose_rule(dict(text=s_, raw=raw))
    if rule not in R.ALLOWED: reasons['rule_'+rule] += 1; continue
    if set(ws) & R.EXCLUDE: reasons['exclude'] += 1; continue
    if set(ws) - R.LEX: reasons['lex'] += 1; continue
    ex = R.final_extra_bad(s_)
    if ex: reasons[ex] += 1; continue
    tk = sp.encode(s_)
    if min(tk) <= 0 or max(tk) >= 1024 or sp.decode(tk) != s_: reasons['token'] += 1; continue
    passed.append(dict(speaker=r['speaker'], path=r['path'], raw=raw, text=s_, words=len(ws), rule=rule, tokens=' '.join(map(str,tk)), tags=R.tags_of(s_), target=' '.join(w for w in targets if w in ws), votes=r.get('votes',''), shard=r.get('shard',''), i=r.get('i','')))
print('pass', len(passed), 'speakers', len({r['speaker'] for r in passed}), 'reasons', dict(reasons.most_common(15)))
sps = {r['speaker'] for r in passed}
print('new_vs_hist', len(sps - people_hist), 'new_vs_091', len(sps - prev))
wc = collections.Counter(w for r in passed for w in set(r['text'].split()))
print('targets', {w: wc[w] for w in targets if wc[w]})
for w in targets[:12]:
    rr=[r for r in passed if w in r['text'].split()]
    for x in rr[:3]: print('  ex', w, x['speaker'][:10], '|', x['raw'])
C.save_csv(os.path.join(C.WORK, 'orph091_text_pass.csv'), passed)