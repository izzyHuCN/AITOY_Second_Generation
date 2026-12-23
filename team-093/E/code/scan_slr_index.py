# -*- coding: utf-8 -*-
import sys, os, re, csv, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C
import rules92 as R
D0 = C.D0
META = C.META
held, block, aud, prev, people_hist = C.get_locks(); C.reset_temp()
q = C.rows(os.path.join(D0, '092', 'content', 'combined.csv'))
qtexts = {C.canon(r['question']) for r in q}
man92 = C.rows(os.path.join(D0, '092', 'short', 'manifest.csv'))
man92_texts = {C.canon(r['text']) for r in man92}
TARGETS = ['happy','mad','sad','miss','hungry','not','no','never',"don't","didn't","can't","won't","isn't","aren't","wasn't","couldn't","wouldn't","shouldn't",'game','paper','class','food','toy','school','teacher','book','play','friend','friends','angry','sorry','tired','afraid','scared','lonely','worried','nervous','glad','excited','bored','sleep','want','feel','help','love','stop','please','correct','instead','wrong','again','together']

def scan(name, records):
    reasons = collections.Counter(); passed = []
    for rid, speaker, raw in records:
        s = C.norm(raw); ws = s.split()
        if not 2 <= len(ws) <= 5: reasons['len'] += 1; continue
        cs = C.canon(s)
        if speaker in held['speaker']: reasons['held_speaker'] += 1; continue
        if cs in held['text']: reasons['held_text'] += 1; continue
        if cs in qtexts: reasons['q7000'] += 1; continue
        if cs in man92_texts: reasons['used92'] += 1; continue
        if set(ws) & block: reasons['block'] += 1; continue
        if '...' in raw or re.search(r'[^A-Za-z\' ?.,!-]', raw): reasons['format'] += 1; continue
        # rules requiring raw punctuation: use derived raw with .
        rr = raw.strip()
        if not re.search(r'[.?!]["\'’]*$', rr): rr = rr + '.'
        rule = R.choose_rule(dict(text=s, raw=rr))
        if rule not in R.ALLOWED: reasons['rule_' + rule] += 1; continue
        if set(ws) & R.EXCLUDE: reasons['exclude'] += 1; continue
        if set(ws) - R.LEX: reasons['lex'] += 1; continue
        ex = R.final_extra_bad(s)
        if ex: reasons[ex] += 1; continue
        sp = C.get_sp(); tk = sp.encode(s)
        if min(tk) <= 0 or max(tk) >= 1024 or sp.decode(tk) != s: reasons['token'] += 1; continue
        tg = [w for w in TARGETS if w in ws]
        passed.append(dict(id=rid, speaker=speaker, raw=rr, text=s, words=len(ws), rule=rule, target=' '.join(tg), tags=R.tags_of(s), tokens=' '.join(map(str, tk))))
    sps = {r['speaker'] for r in passed}
    newh = sps - people_hist; newp = sps - prev
    print(f'== {name}: lines={len(records)} pass={len(passed)} speakers={len(sps)} new_vs_hist={len(newh)} new_vs_091={len(newp)}')
    print('   reasons', dict(reasons.most_common(10)))
    wc = collections.Counter(w for r in passed for w in set(r['text'].split()))
    print('   targets', {w: wc[w] for w in TARGETS if wc[w]})
    print('   speakers sample', sorted(sps)[:12])
    return passed

# SLR83
p = os.path.join(META, 'slr83_line_index_all.csv')
recs = []
for line in open(p, encoding='utf-8-sig'):
    parts = [x.strip() for x in line.split(',')]
    if len(parts) < 3: continue
    lid, fid = parts[0], parts[1]
    txt = ','.join(parts[2:]).strip().strip('"')
    # speaker key from fid: prefix_word_number
    sp = fid.split('_')
    speaker = 'slr83:' + (sp[0] + '_' + sp[1] if len(sp) >= 2 else fid)
    recs.append((fid, speaker, txt))
p83 = scan('slr83', recs)
C.save_csv(os.path.join(C.WORK, 'slr83_text_pass.csv'), p83)

# SLR70
recs = []
for fn, pre in (('slr70_line_index_female.tsv', 'ngf'), ('slr70_line_index_male.tsv', 'ngm')):
    for line in open(os.path.join(META, fn), encoding='utf-8-sig'):
        parts = line.rstrip('\n').split('\t')
        if len(parts) < 2: continue
        fid, txt = parts[0].strip(), parts[1].strip()
        sp = fid.split('_')
        speaker = 'slr70:' + (sp[0] + '_' + sp[1] if len(sp) >= 2 else fid)
        recs.append((fid, speaker, txt))
p70 = scan('slr70', recs)
C.save_csv(os.path.join(C.WORK, 'slr70_text_pass.csv'), p70)
