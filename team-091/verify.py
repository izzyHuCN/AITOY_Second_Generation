"""Offline verification. Run with Python 3.10+, no credentials or device."""
from adapter import ROOT,Index,digest
import csv,json
if not __debug__:raise RuntimeError('enable assertions')
for ln in (ROOT/'SHA256SUMS').read_text('utf8').splitlines():
    h,s=ln.split('  ',1)
    assert digest(ROOT/s)==h,s
a=Index('replay'); b=Index('revised')
for bank in (a,b):
    for col in ('question','answer','id'):
        assert len(set(r[col].strip().casefold() for r in bank.rows))==5000
changed=[i for i,(x,y) in enumerate(zip(a.rows,b.rows),1) if x['id']!=y['id']]
assert len(changed)==40 and min(changed)>1000
def rows(f):
    with (ROOT/f).open(encoding='utf-8-sig',newline='')as stream:return list(csv.DictReader(stream))
assert {int(r['slot']) for r in rows('changes.csv')}==set(changed)
assert len(rows('review.csv'))==132
combined=b.rows+rows('additional.csv')
for key in ('id','question','answer','intent'):
    assert len(set(x[key].strip().casefold() for x in combined))==5315
assert len(rows('additional_review.csv'))==64
assert len(rows('retained_review.csv'))==134
for x in json.loads((ROOT/'fixtures.json').read_text('utf8')):
    event=a.transfer(a.sha,x['ctc'],x['lm'],x['frames'],x['ids'],x['scores'])
    assert len(event['candidates'])==3
assert not a.transfer(a.sha,'','',1,[0,0,0],[0,0,0])['candidates']
for h,ids,s in [(b.sha,[1,2,3],[-1,-2,-3]),(a.sha,[1,1,2],[-1,-2,-3]),(a.sha,[5001,1,2],[-1,-2,-3]),(a.sha,[1,2,3],[-2,-1,-3])]:
    try:a.transfer(h,'','',1,ids,s)
    except ValueError:pass
    else:raise AssertionError('bad event accepted')
print('PASS 2 x 5000 + 315, 40 replacements, 132 decisions, replay and invalid input checks')
