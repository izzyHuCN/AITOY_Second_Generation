import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
rs = C.rows(os.path.join(C.WORK, 'vctk_text_candidates.csv'))
sps = {r['speaker'] for r in rs}
used = {r['speaker'] for r in rs if r['used92'] == '1'}
print('n', len(rs), 'speakers', len(sps), 'used92 speakers', len(used), 'new', len(sps-used))
print('speakers sorted', sorted(sps))
TARGETS = ['happy','mad','sad','miss','hungry','not','no','never',"don't","didn't","can't","won't","isn't","aren't","wasn't","couldn't","wouldn't","shouldn't",'game','paper','class','food','toy','school','teacher','book','play','friend','friends','angry','sorry','tired','afraid','scared','lonely','worried','nervous','glad','excited','bored','sleep','want','feel','help','love','stop','please','correct','instead','wrong','again','together']
for w in TARGETS:
    rr = [r for r in rs if w in r['text'].split()]
    if rr: print(' ', w, len(rr), 'sp', len({r['speaker'] for r in rr}))
for w in ['happy','mad','sad','miss','hungry','not','sorry','game','paper','class','food','toy','angry','scared','lonely','friend']:
    rr = [r for r in rs if w in r['text'].split()]
    for r in rr[:5]: print('   ex', w, r['speaker'], '|', r['raw'], '| used92', r['used92'])
# mismatch with 092 manifest
D0 = C.D0
m = C.rows(os.path.join(D0, '092', 'short', 'manifest.csv'))
mv = [r for r in m if r['source'] == 'VCTK']
print('092 vctk rows', len(mv), 'speakers', len({r['speaker'] for r in mv}), collections.Counter(r['speaker'] for r in mv).most_common(8))
mid = {r['speaker'] + '|' + r['path'].split('/')[-1].split('_mic')[0] for r in mv}
print('sample 092 vctk', [(r['speaker'], r['path'], r['text']) for r in mv[:6]])