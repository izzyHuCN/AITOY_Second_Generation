"""Count surface-form hits and distinct speaker IDs, with no cross-provider identity inference."""
from pathlib import Path
import csv,re,collections,json
p=Path(__file__).resolve().parent
def rows(f):
 with (p/f).open(encoding='utf-8-sig',newline='')as h:return list(csv.DictReader(h))
def ws(t):return re.findall("[a-z]+(?:'[a-z]+)?",t.lower().replace("’","'"))
bank=rows('content/combined.csv');assert len(bank)==7000 and rows('../091/content/combined.csv')==bank[:5315]
for k in ('id','question','answer'):
 assert len({re.sub('[^a-z0-9]','',r[k].lower())for r in bank})==7000
old=rows('../091/asr/old.csv')+rows('../091/asr/new.csv')
inc=rows('short/manifest.csv');assert len(inc)==1499 and len(old)==14795
freq=collections.Counter(w for r in bank for w in set(ws(r['question'])))
exact={tuple(ws(r['question']))for r in bank}
def stats(data):
 allsp=collections.defaultdict(set);short=collections.defaultdict(set);n=0;hit=set()
 for r in data:
    words=ws(r['text']);s=r['speaker']
    if tuple(words) in exact:hit.add(tuple(words))
    if 2<=len(words)<=5:n+=1
    for w in words:
        allsp[w].add(s)
        if 2<=len(words)<=5:short[w].add(s)
 return allsp,short,n,len(hit)
a,b,c,h=stats(old);e,f,g,j=stats(inc)
items=[]
for w,n in freq.most_common():
 items.append(dict(word=w,questions=n,old_speakers=len(a[w]),old_short_speakers=len(b[w]),added_short_speakers=len(f[w]),all_short_speakers=len(b[w]|f[w])))
with (p/'word_coverage.csv').open('w',encoding='utf-8-sig',newline='')as fp:
 wr=csv.DictWriter(fp,list(items[0]));wr.writeheader();wr.writerows(items)
result=dict(words=len(freq),old_short_count=c,inc_short_count=g,prior_exact_questions=h,added_exact_questions=j,prior_word_count=sum(bool(a[w])for w in freq),word_count=sum(bool(a[w]|e[w])for w in freq),prior_short_word_count=sum(bool(b[w])for w in freq),short_word_count=sum(bool(b[w]|f[w])for w in freq))
print(result)
print([r['word']for r in items if r['all_short_speakers']<5][:22])
for r in items:
 if r['word']in ['sad','happy','mad','miss','hungry','not']:print(list(r.values()))
(p/'lexical.json').write_text(json.dumps(result,indent=2))
