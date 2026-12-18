"""Frozen host-only text baseline. The prediction stage has no access to cases.csv."""
import csv,json,sys
from pathlib import Path
import match_core
D=Path(__file__).resolve().parent
labels=json.loads((D/'topics.json').read_text(encoding='utf-8'))
lookup={v:k for k,v in labels.items()}
def predict(m,prev,line):
    s=match_core.CoreSession(m)
    if prev=='pending':s.pending=('SC-04',8)
    elif prev not in ('none','speaking'):s.parent=(lookup[prev],25)
    y=s.handle(line,now=1)
    k=y.get('id','')
    if y.get('evidence',y.get('reason',''))=='followup':k+='.1'
    return {'action':y['action'],'topic':labels[k] if k else ''}
def predict_all():
    m=match_core.load_matcher(expanded_index=True)
    with (D/'inputs.csv').open(encoding='utf-8-sig',newline='') as f:
        return [predict(m,r['previous_topic'],r['utterance']) for r in csv.DictReader(f)]
if __name__=='__main__':
    from collections import Counter
    predictions=predict_all()
    import score
    expected=score.read(D.parent/'data/044_text_expanded_predictions.csv')
    if predictions!=expected:raise ValueError('baseline mismatch')
    print(Counter(score.score(predictions)))
