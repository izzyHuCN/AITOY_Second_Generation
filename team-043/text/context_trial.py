"""Post-hoc lexical rescue for follow-ups. Proposals only. Not a product policy."""
from collections import Counter,defaultdict
from pathlib import Path
import json,re,sys,csv
import reproduce as base
D=Path(__file__).resolve().parent
IGNORE=set("i you my your we they our them do does did am is are can could should would will be it its a an the at to on about in of for if and or that this those there with what how why where which when who get me have has make want".split())
BLOCK=set("no not never don't dont can't cannot cancel pause play stop skip forget").union({"isn't","won't","wouldn't","didn't","doesn't"})
def evidence(text):
    words=re.findall("[a-z']+",text.lower().replace("’","'"))
    if BLOCK.intersection(words):return set()
    def stem(w):
        if len(w)>5 and w.endswith('ing'):return w[:-3]
        return w[:-1] if w.endswith('s') and len(w)>4 else w
    return {stem(w) for w in words if w not in IGNORE and len(w)>2}
groups=defaultdict(list)
owners=defaultdict(set)
bank=list(map(json.loads,(D.parent/'bank.jsonl').read_bytes().splitlines()))
for row in bank:
    group=row['intent']
    words=evidence(row['question'])
    for w in words:owners[w].add(group)
    if row['parent']:groups[row['parent']].append((group,words))
def rescue(parent,line):
    words=evidence(line)
    hits=set()
    for group,prototype in groups.get(parent,()):
        shared=words&prototype
        if len(shared)>=2 or any(len(w)>=4 and len(owners[w])==1 for w in shared):
            hits.add(group)
    return next(iter(hits)) if len(hits)==1 else None
def route(m,prev,line):
    pred=base.predict(m,prev,line)
    if pred['action'] not in ('clarify','recover') or prev not in base.lookup:return pred
    k=rescue(base.lookup[prev],line)
    if k:return dict(action='confirm',topic=base.labels[k])
    return pred
if __name__=='__main__':
    m=base.match_core.load_matcher(expanded_index=True)
    with (D/'inputs.csv').open(encoding='utf-8-sig',newline='') as f:
        predictions=[route(m,x['previous_topic'],x['utterance']) for x in csv.DictReader(f)]
    # Gold is accessed only after inference. This trial was designed after reading baseline failures.
    import score
    cases=score.read(D/'cases.csv')
    verdicts=score.score(predictions)
    for kind in ['all','followup','missing_context','wrong_context']:
        ix=[i for i,r in enumerate(cases) if kind=='all' or r['phenomenon']==kind]
        if ix:print(kind,dict(Counter(verdicts[i] for i in ix)))
    follow=[r for r in cases if r['phenomenon']=='followup']
    negative=[(p,r['utterance']) for r in follow for p in groups if base.labels[p]!=r['previous_topic']]
    print('wrong-parent rescue flags',sum(bool(rescue(p,x)) for p,x in negative),'/',len(negative))
    print('rescued with expected context',sum(rescue(base.lookup[r['previous_topic']],r['utterance'])==base.lookup[r['expected_topic']] for r in follow),'/',len(follow))
