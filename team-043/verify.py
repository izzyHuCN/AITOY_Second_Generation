"""Offline checks for the handoff. Run without -O."""
from pathlib import Path
import hashlib,json,csv
root=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError('run without -O')
seen=set()
for line in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines():
    h,name=line.split('  ',1)
    path=(root/name).resolve()
    assert root in path.parents and path not in seen
    assert hashlib.sha256(path.read_bytes()).hexdigest()==h,name
    seen.add(path)
from demo import check
qa=check()
assert len({(r['intent'],r['answer'].strip()) for r in qa})==61
def rows(f):
    with (root/f).open(encoding='utf8',newline='') as h:return list(csv.DictReader(h))
native=next(r for r in rows('data/control_native_metrics.csv') if r['model']=='parent' and r['split']=='four')
assert [int(native[k]) for k in ['n','hit','base1','base0','safe1','safe0']]==[800,645,242,2,335,2]
board=rows('data/board043.csv')
assert len(board)==4 and sum(int(r['played']) for r in board)==3
assert sum(int(r['original']) for r in board)==1
assert len(rows('text/inputs.csv'))==len(rows('text/cases.csv'))==179
assert all(int(r['chars'])==19892 and abs(int(r['errors'])/19892-float(r['CER']))<1e-8 for r in rows('data/044_gpu_metrics.csv'))
print('verified',len(seen),'files, 1000 questions, 61 answers, 179 dialogue scenarios')
