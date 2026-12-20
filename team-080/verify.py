"""Offline, standard library only. Run with python -B team-080/verify.py."""
import csv, hashlib, json
from pathlib import Path
if not __debug__:
    raise RuntimeError("Run without -O")
p=Path(__file__).resolve().parent
seen=set()
for line in (p/'SHA256SUMS').read_text('utf8').splitlines():
    digest,rel=line.split('  ',1)
    path=(p/rel).resolve()
    assert path.is_relative_to(p) and path.is_file() and rel not in seen,rel
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,rel
    seen.add(rel)
def rows(f):
    with (p/'metrics'/f).open(encoding='utf8',newline='')as h:return list(csv.DictReader(h))
s=json.loads((p/'STATUS.json').read_bytes())
runs=s['playback_077']
for a in runs.values():
    assert sum(a['answers'].values())==a['valid']==a['all_ms'][0]
    assert a['group']==a['answers']['correct']+a['correct_rejected']
for k in ('correct','wrong','reject'):
    assert runs['total']['answers'][k]==sum(runs[g]['answers'][k] for g in ('A01','A02'))
for a in s['diagnostic_078'].values():
    assert a['correct']+a['wrong']+a['reject']==a['n']==12
for a in s['diagnostic_079'].values():
    assert sum(a['results'].values())==a['n']==8 and a['silent']==4
assert s['trial_080']['captures']==0 and s['trial_080']['new_live_score'] is None
pulses=rows('counterfactual_summary.csv')
total,=[r for r in pulses if r['kind']=='all']
for k in total:
    if k!='kind':assert int(total[k])==sum(int(r[k])for r in pulses if r['kind']!='all')
assert int(total['n'])==563 and int(total['end_changed'])==0
for i in range(4):
    assert sum(int(r['n'])for r in rows('stress_summary.csv')if int(r['arm'])==i)==703
clip=[r for r in rows('summary080.csv')if r['policy']=='candidate']
assert sum(int(r['n'])for r in clip)==4160
for r in clip:assert sum(int(r[k])for k in ('correct','wrong','miss','risk','skip'))==int(r['n'])
for seed in ('144','145'):
    group=[r for r in rows('asr080.csv')if r['seed']==seed]
    for domain in ['cv','earlier','vctk','weak','pulse','color']:
        a={r['arm']:r for r in group if r['dataset']==domain}
        assert set(a)=={'S','C','A'} and len(set(r['n']for r in a.values()))==1
        if domain in ('cv','earlier'):assert float(a['A']['wer'])>float(a['S']['wer'])
print('PASS',len(seen),'hashes, playback totals, diagnostic denominators, 563 pairs, 4160 clip replays, 2 seeds')
