"""Verify aggregate evidence and text fixtures. No microphone, serial port or network."""
from pathlib import Path
import json, csv, hashlib, re
if not __debug__:raise RuntimeError('Assertions required')
p=Path(__file__).resolve().parent
def read(name):return (p/name).read_bytes()
def rows(name):return list(csv.DictReader(read(name).decode('utf8').splitlines()))
def require(row,**expected):
    for k,v in expected.items():assert int(row[k])==v,(k,row[k],v)
items=set()
for line in read('SHA256SUMS').decode().splitlines():
    digest,name=line.split('  ',1)
    assert (p/name).resolve().is_relative_to(p) and name not in items
    assert hashlib.sha256(read(name)).hexdigest()==digest,name
    items.add(name)
s=json.loads(read('STATUS.json'));live=s['live']
assert live['direct']+live['clarify']==live['playbacks']==57
assert live['accuracy'] is None and not s['production_accepted']
bank=read('../team-043/bank.jsonl')
assert hashlib.sha256(bank).hexdigest()==s['bank_sha256']
b=[json.loads(line)for line in bank.splitlines()];by={q['question']:q for q in b}
assert len(b)==len({q['id']for q in b})==1000
assert len({q['intent']for q in b})==len({q['answer']for q in b})==61
assert sum(bool(q['parent']) for q in b)==120
cards=[r.split('   ',1)[1].replace('↳  ','')for r in read('cards/experience.md').decode().splitlines() if r.startswith('- ')]
assert len(cards)==50 and len({by[t]['intent']for t in cards})==50
for i,t in enumerate(cards):
    if by[t]['parent']:assert i and by[t]['parent']==by[cards[i-1]]['intent']
a=rows('cards/transfer.csv')
assert len(a)==100
for i in range(0,88,2):
    assert a[i]['prompt'] in by and a[i+1]['prompt'] not in by
    assert a[i]['expected_group']==by[a[i]['prompt']]['intent']==a[i+1]['expected_group']
r={(q['seed'],q['slice']):q for q in rows('data/ablation.csv')}
for sd in ['144','145']:
    for k in ['n','top','old','old_err','new','new_err']:
        assert sum(int(r[sd,'four_'+x][k])for x in ['first','follow'])==int(r[sd,'four_all'][k])
require(r['144','four_all'],n=800,top=734,old=527,new=595,old_err=2,new_err=4)
require(r['144','six_paraphrase'],n=264,top=175,new=97,new_err=13)
require(r['144','six_literal'],n=264,top=256,new=240,new_err=2)
for q in rows('data/heads.csv'):
    assert int(q['top'])==int(r[q['seed'],'four_all']['top'])+int(q['gained'])-int(q['lost'])
require(rows('data/two_voices.csv')[0],n=2000,candidate_right=1952,candidate_wrong=3)
require(rows('data/familiar.csv')[0],n=1000,new_ok=953,new_err=0)
stress={q['kind']:q for q in rows('data/stress.csv')}
require(stress['noise_reduce'],n=800,right=286,wrong=5)
assert len(re.findall(r'^\|\d{3}\|',read('HISTORY.md').decode(),flags=re.M))==74
for f in p.rglob('*.md'):
    for link in re.findall(r'\]\(([^)]+)\)',f.read_text(encoding='utf8')):
        if not link.startswith('https://'):assert (f.parent/link.split('#')[0]).is_file(),link
print('PASS',len(items),'hashes, corpus, contexts, 74 batches and aggregate metrics')
