"""Offline scoring only. Supply a CSV in input order with action and topic columns."""
import csv,sys
from pathlib import Path
from collections import Counter
def read(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def score(pred):
    cases=read(Path(__file__).with_name('cases.csv'))
    if len(pred)!=len(cases):raise ValueError('Expected one prediction per input')
    out=[]
    for x,y in zip(cases,pred):
        action=y['action'];topic=y['topic']
        if action not in ('confirm','answer','clarify','deny','decline','pause','cancel','outside','recover','listen') or bool(topic)!=(action in ('confirm','answer')):
            raise ValueError('Check action and topic')
        expected=x['expected_action']
        if topic:
            tag='false_offer' if expected!='answer' else ('correct' if topic==x['expected_topic'] else 'wrong_group')
        elif expected=='answer':tag='missed'
        elif action==expected or (action=='recover' and expected=='outside'):tag='correct'
        else:tag='withheld_wrong_action'
        out.append(tag)
    return out
if __name__=='__main__':print(dict(Counter(score(read(sys.argv[1])))))
