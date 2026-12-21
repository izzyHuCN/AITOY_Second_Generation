"""Map fixed-point full CTC scores to immutable IDs. This code never chooses a reply."""
import csv,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def digest(file):return hashlib.sha256(file.read_bytes()).hexdigest()
class Index:
    def __init__(self,version):
        versions=json.loads((ROOT/'banks.json').read_text('utf8'))
        meta=versions[version]
        path=ROOT/meta['path']
        self.sha=digest(path)
        if self.sha!=meta['sha256']:raise ValueError('index digest')
        with path.open(encoding='utf-8-sig',newline='')as stream:
            self.rows=list(csv.DictReader(stream))
        if len(self.rows)!=meta['rows']:raise ValueError('count')
    def transfer(self,sha256,ctc_text,lm_text,frames,ids,scores):
        if self.sha!=sha256:raise ValueError('different bank')
        if not isinstance(ctc_text,str) or not isinstance(lm_text,str):raise TypeError('text')
        if type(frames)!=int or not 1<=frames<=152:raise ValueError('frames')
        if len(ids)!=3 or len(scores)!=3:raise ValueError('arity')
        items=[];prev=0;seen=set();ended=False
        for slot,value in zip(ids,scores):
            if type(slot)!=int or type(value)!=int:raise TypeError('integer')
            if slot==0:
                if value:raise ValueError('padding')
                ended=True
                continue
            if ended or slot in seen or not 1<=slot<=len(self.rows):raise ValueError('slot')
            if value>prev or value< -2147483647:raise ValueError('score')
            prev=value;seen.add(slot)
            items.append(dict(slot=slot,id=self.rows[slot-1]['id'],ctc_logp=value/1e6,clamped=value==-2147483647))
        return dict(bank_sha256=self.sha,ctc_text=ctc_text,lm_text=lm_text,frames=frames,candidates=items)
