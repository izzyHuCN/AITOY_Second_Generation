# -*- coding: utf-8 -*-
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import rules92 as R
D0 = C.D0
held, block, aud, prev, people_hist = C.get_locks(); C.reset_temp()
q7000 = C.rows(os.path.join(D0, '092', 'content', 'combined.csv'))
qtexts = {C.canon(r['question']) for r in q7000}
man92 = C.rows(os.path.join(D0, '092', 'short', 'manifest.csv'))
man92txt = {C.canon(r['text']) for r in man92}
m92spk = {r['speaker'] for r in man92}
Y = os.path.join(D0, '091', 'asr')
oldnew = C.rows(os.path.join(Y, 'old.csv')) + C.rows(os.path.join(Y, 'new.csv'))
oldtxt = {C.canon(r['text']) for r in oldnew}
ev91 = C.read_json(os.path.join(Y, 'eval.json'))['samples']
evtxt = {C.canon(r['ref']) for r in ev91}
evspk = set()
for pool in ('ext','dev'):
    for mode in ('normal','weak_noise'):
        for line in open(os.path.join(D0,'090','asr',f'pairs_{pool}_{mode}.jsonl'),encoding='utf-8'):
            if line.strip(): evspk.add(__import__('json').loads(line)['speaker'])
TARGETS = ['happy','mad','sad','miss','hungry','not','no','never',"don't","didn't","can't","won't","isn't","aren't","wasn't","couldn't","wouldn't","shouldn't",'game','paper','class','food','toy','school','teacher','book','play','friend','friends','angry','sorry','tired','afraid','scared','lonely','worried','nervous','glad','excited','bored','sleep','want','feel','help','love','stop','please','correct','instead','wrong','again','together']
sp = C.get_sp()
used92 = {('lib_1_34',34),('lib_1_7',7),('lib_1_52',52),('lib_1_18',18),('lib_2_33',33),('lib_2_32',32),('lib_2_4',4),('lib_2_21',21),('lib_2_52',52),('lib_2_24',24),('lib_2_11',11),('lib_2_93',93),('lib_2_89',89)}
used_shards = {('1',46-42)}  # placeholder
used1 = {'34','7','52','18'}; used2 = {'33','32','4','21','52','24','11','93','89'}
reasons_all = collections.Counter(); passrows=[]; byshard = collections.defaultdict(list)
for i in (1,2):
    pool = C.rows(os.path.join(D0,'092','short',f'pool{i}.csv'))
    print('pool', i, len(pool))
    for r in pool:
        shard = r['shard']
        if (i==1 and shard in used1) or (i==2 and shard in used2): continue
        raw = r.get('raw') or ''; s_ = r.get('text') or C.norm(raw); ws = s_.split(); cs = C.canon(s_)
        spk = r['speaker']; reasons=''
        if spk in held['speaker']: reasons='held_speaker'
        elif C.sha_bytes(spk.encode())[:10] in evspk: reasons='eval_speaker'
        elif cs in held['text'] or cs in oldtxt or cs in man92txt or cs in evtxt: reasons='held_text'
        elif cs in qtexts: reasons='q7000'
        elif not 2 <= len(ws) <= 5: reasons='len'
        elif set(ws) & block: reasons='block'
        else:
            sb = R.sentence_basic(raw, held['text'])
            if not sb: reasons='format'
            elif sb != s_: reasons='normdiff'
            else:
                rule = R.choose_rule(dict(text=s_, raw=raw))
                if rule not in R.ALLOWED: reasons='rule_'+rule
                elif set(ws) & R.EXCLUDE: reasons='exclude'
                elif set(ws) - R.LEX: reasons='lex'
                elif R.final_extra_bad(s_): reasons='extra_' + str(R.final_extra_bad(s_))
                else:
                    tk = sp.encode(s_)
                    if min(tk) <= 0 or max(tk) >= 1024 or sp.decode(tk) != s_: reasons='token'
        if reasons: reasons_all[reasons]+=1; continue
        rec = dict(split=i, shard=shard, path=r['path'], speaker=spk, raw=raw, text=s_, words=len(ws), tokens=' '.join(map(str,tk)), tags=R.tags_of(s_), target=' '.join(w for w in TARGETS if w in ws), row=r['row'], snr=r.get('snr',''), rule=rule, new_hist=int(spk not in people_hist), new_091=int(spk not in prev), not92=int(spk not in m92spk))
        passrows.append(rec); byshard[(i,shard)].append(rec)
print('E text pass (unused shards)', len(passrows), 'speakers', len({r['speaker'] for r in passrows}), 'reasons', dict(reasons_all.most_common(12)))
sps = {r['speaker'] for r in passrows}
print('new_vs_hist', len(sps-people_hist), 'new_vs_091', len(sps-prev), 'not in 092 speakers', len(sps-m92spk))
tc = collections.Counter(w for r in passrows for w in set(r['text'].split()))
print('targets', {w: tc[w] for w in TARGETS if tc[w]})
print('shards with pass', len(byshard))
# simpler print sorted
for k, rr in sorted(byshard.items(), key=lambda kv: -len(kv[1]))[:30]:
    ss={r['speaker'] for r in rr}; tc2=collections.Counter(w for r in rr for w in set(r['text'].split()))
    print(' shard', k, 'n', len(rr), 'sp', len(ss), 'newhist', len(ss-people_hist), 'new091', len(ss-prev), 'not92', len(ss-m92spk), 'top', {w:tc2[w] for w in TARGETS[:12] if tc2[w]})
C.save_csv(os.path.join(C.WORK,'lib_unused_e_text_pass.csv'), passrows)
C.save_csv(os.path.join(C.WORK,'lib_byshard.csv'), [dict(split=k[0], shard=k[1], n=len(v), sp=len({r['speaker'] for r in v})) for k,v in sorted(byshard.items(), key=lambda kv:(int(kv[0][0]), int(kv[0][1])))])