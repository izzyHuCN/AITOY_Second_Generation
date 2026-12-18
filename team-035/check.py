"""Offline review, Python >=3.10. No microphone or networking."""
import csv, hashlib, json, struct, sys
from pathlib import Path
root = Path(__file__).resolve().parent
pub = root/'research/032_总控验收/public33'
def read(file):
    return [json.loads(x) for x in (root/'language/corpus'/file).read_bytes().splitlines()]
qa = read('base.jsonl')
full = read('recording_2000.jsonl')
assert len({x['id'] for x in qa}) == len(qa) == 1000
assert len({(x['intent'],x['answer'].strip()) for x in qa}) == 61
assert len(full) == len({x['id'] for x in full}) == 2000
index = {x['id']:x for x in full}
assert all(all(index[x['id']][k]==v for k,v in x.items()) for x in qa)
split = json.loads((pub/'split.json').read_bytes())
tr, va = [set(split[k+'_sample_ids']) for k in ('train','val')]
with (pub/'manifest.csv').open(encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
assert len(rows)==len(tr|va)==2920 and len(tr)==2480 and len(va)==440
assert tr|va == {x['sample_id'] for x in rows}
def speakers(ids):
    return {x['speaker'] for x in rows if x['sample_id'] in ids}
assert not speakers(tr)&speakers(va)
blob = (root/'F40000.bin').read_bytes()
assert hashlib.sha256(blob).hexdigest()=='709833bad6a983e2da6141f7805f1b64a485f1b674af405dfec7b0eb77267072'
assert struct.unpack('<4sIII',blob[:16])==(b'X1W1',1,14,0)
print('OK 1000/61 + 1000 | train/val speakers',len(speakers(tr)),len(speakers(va)),'| X1W1',len(blob))
if len(sys.argv)==1:
    sys.exit()
sys.path.insert(0,str(pub))
import torch, numpy as np, frontend, model_x1
torch.set_num_threads(1)
net = model_x1.CTCNet().eval()
pos = 16
with torch.inference_mode():
    for tensor in net.state_dict().values():
        values = np.frombuffer(blob, dtype='<f4', count=tensor.numel(), offset=pos).copy()
        tensor.copy_(torch.from_numpy(values).view_as(tensor))
        pos += values.nbytes
    assert pos==len(blob)
    smoke = sys.argv[1]=='--smoke'
    pcm = np.zeros(16000,dtype=np.int16) if smoke else frontend.read_wav(sys.argv[1])
    if not 1600<=len(pcm)<=160000: raise ValueError('0.1 to 10 seconds')
    feat = frontend.process(pcm,json.loads((pub/'pipeline.json').read_bytes()))['feat']
    logp = net(feat.T[None].contiguous()).log_softmax(-1).transpose(0,1)
    assert torch.isfinite(logp).all() and logp.size(2)==29
    print('frames',len(logp))
    if not smoke and np.max(np.abs(pcm.astype(float)))<32: sys.exit('quiet')
    labels = [frontend.encode(x['question']) for x in qa]
    scores = []
    for start in range(0,len(labels),32):
        batch = labels[start:start+32]
        lengths = torch.tensor(list(map(len,batch)))
        loss = torch.nn.functional.ctc_loss(logp.expand(-1,len(batch),-1).contiguous(),
            torch.tensor(sum(batch,[])),torch.full_like(lengths,len(logp)),lengths,reduction='none')
        scores.extend(loss.tolist())
    import math
    ids = sorted((i for i,v in enumerate(scores) if math.isfinite(v)), key=scores.__getitem__)
    if smoke:
        assert ids
        print('forward + exhaustive CTC OK')
    else:
        print('Diagnostic candidates only. No acceptance gate.')
        for i in ids[:3]: print(qa[i]['id'],qa[i]['question'],round(scores[i],3))
