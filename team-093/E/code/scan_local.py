import csv, json, collections, pathlib, re, sys
D0 = pathlib.Path(r'C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集')
S = D0 / '092' / 'short'
def rows(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

man = rows(S / 'manifest.csv')
man_paths = {r['path'] for r in man}
man_speak = collections.Counter(r['speaker'] for r in man)
print('092 manifest', len(man), 'speakers', len(man_speak))

# gather checked candidates
pool = {}
for p in S.glob('checked_*.json'):
    z = json.loads(p.read_bytes())
    print(p.name, 'reasons', z.get('reason'), 'accepted', len(z.get('accepted', [])))
    for q in z.get('accepted', []):
        pool[q['path']] = q
print('pool total', len(pool))

audio = {p.name for p in (S / 'audio').iterdir() if p.is_file()}
extra = sorted(audio - man_paths)
print('audio not in manifest', len(extra))
extra_in_pool = [q for q in pool.values() if q['path'] in set(extra)]
print('extras present in checked pool', len(extra_in_pool), 'speakers', len({q['speaker'] for q in extra_in_pool}))
# why excluded: use select92 rules? Instead get counts by tag and rule later.

# show some extra texts
for q in extra_in_pool[:40]:
    print('  ', q['speaker'], '|', q['text'], '|', q.get('tags'))

# VCTK manifest
m69 = rows(D0 / '069' / 'extra' / 'manifest.csv')
by_role = collections.defaultdict(set)
for r in m69:
    by_role[r['role']].add(r['speaker'])
print('VCTK 069 speakers candidate', len(by_role['candidate']), 'hold', len(by_role['hold']))
print('candidate ids', sorted(by_role['candidate']))
print('holds', sorted(by_role['hold']))
used92 = {r['speaker'] for r in man if r['source'] == 'VCTK'}
print('used92 VCTK', len(used92), sorted(used92))
print('candidate not used92', len(by_role['candidate'] - used92))
print('rows candidate', sum(1 for r in m69 if r['role']=='candidate'), 'hold', sum(1 for r in m69 if r['role']=='hold'))
print('sample cand rows')
for r in m69[:5]:
    print(r)
