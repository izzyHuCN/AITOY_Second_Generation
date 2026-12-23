# -*- coding: utf-8 -*-
"""E/093 local helpers. Read-only on shared baselines; all writes stay inside E/."""
import os, sys, csv, json, re, hashlib, tempfile, time, collections, io
E = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D0 = os.path.dirname(os.path.dirname(E))
# E = 真人定向采集/093/E -> D0 = 真人定向采集
WORK = os.path.join(E, 'work')
TMP = os.path.join(WORK, 'tmp')
META = os.path.join(WORK, 'meta')
EXPORT = os.path.join(E, 'export')
AUDIO_DIR = os.path.join(WORK, 'audio')
HOLDOUT = os.path.join(E, 'work', 'holdout')
for _d in (TMP, META, EXPORT, AUDIO_DIR, HOLDOUT):
    os.makedirs(_d, exist_ok=True)
tempfile.tempdir = TMP
os.environ.update(TEMP=TMP, TMP=TMP, TMPDIR=TMP, TORCHINDUCTOR_CACHE_DIR=os.path.join(WORK, 'torch_cache'), OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
R = os.path.dirname(D0)  # core-rebuild? fix below
# Actually D0=.../core-rebuild/真人定向采集 ; transition root = D0/../../..
def _find_up(start, name):
    p = start
    while True:
        c = os.path.join(p, name)
        if os.path.exists(c):
            return p
        q = os.path.dirname(p)
        if q == p:
            raise RuntimeError('not found ' + name)
        p = q
SECOND = None
p = D0
for _ in range(6):
    if os.path.exists(os.path.join(p, 'transition-20261208')):
        SECOND = p
        break
    p = os.path.dirname(p)
TRANS = os.path.join(SECOND, 'transition-20261208')

sys.path[:0] = [os.path.join(D0, '091', 'asr'), os.path.join(D0, '039', 'gpu', 'libs'),
                os.path.join(D0, '085', 'train'), os.path.join(TRANS, 'adult-recording', 'train-deps'),
                os.path.join(D0, '087', 'train'), os.path.join(D0, '064', 'data'), WORK]

def rows(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def save_csv(p, rs, fields=None):
    if fields is None:
        fields = list(rs[0].keys()) if rs else []
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rs)

def dump_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return obj

def read_json(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)

def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()

def sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def canon(t):
    return re.sub('[^a-z]', '', t.lower())

def norm(t):
    return ' '.join(re.findall("[a-z]+(?:'[a-z]+)?", t.lower().replace('\u2019', "'")))

def reset_temp():
    tempfile.tempdir = TMP
    os.environ.update(TEMP=TMP, TMP=TMP, TMPDIR=TMP)

# lazy imports to avoid touching shared temp dirs
_state = {}
def get_sp():
    if 'sp' not in _state:
        import sentencepiece as spm
        tok = os.path.join(TRANS, 'adult-recording', 'gpu-bases', 'stt_en_conformer_ctc_small', 'tokenizer.model')
        from pathlib import Path
        assert sha_file(tok) == 'd9b04033136c5d0413047fe94d2f0ab6cb088d292014bb076ee1700bdac545a9'
        _state['sp'] = spm.SentencePieceProcessor(model_file=tok)
    return _state['sp']

def get_lex():
    if 'lex' not in _state:
        f = os.path.join(SECOND, 'transition-20261116', 'en-library-005', 'pronunciation_sources', 'cmudict.dict')
        lex = {re.sub(r'\(\d+\)$', '', l.split()[0].lower()) for l in open(f, encoding='utf8').read().splitlines() if l.strip()}
        _state['lex'] = lex
    return _state['lex']

def tags_of(t):
    sys.path.insert(0, os.path.join(D0, '091', 'asr'))
    import corpus as c
    return c.tags(t)

def get_locks():
    if 'locks' in _state:
        return _state['locks']
    import corpus as c
    import pack
    import audit64
    # pack.inventory / c.history use relative paths in some helpers; ensure temp dirs are ours before & after
    reset_temp()
    active, held, qs = pack.inventory()
    people, ban, pcms, files, block = c.history()
    reset_temp()
    aud = audit64.Audit()
    reset_temp()
    for k in held:
        held[k].update(aud.ban['file' if k == 'sha' else k])
    Y = os.path.join(D0, '091', 'asr')
    old = rows(os.path.join(Y, 'old.csv')) + rows(os.path.join(Y, 'new.csv'))
    for q in old:
        ban.add(canon(q['text'])); pcms.add(q['pcm']); files.add(q['sha'])
    for q in rows(os.path.join(D0, '069', 'extra', 'manifest.csv')):
        if q['role'] == 'hold': held['speaker'].add(q['speaker'])
    for q in rows(os.path.join(D0, '079', 'acoustic', 'manifest.csv')):
        if q['role'] == 'hold' and q.get('issue') == 'dev': held['speaker'].add(q['speaker'])
    for q in rows(os.path.join(D0, '087', 'train', 'manifest.csv')):
        ban.add(canon(q['text'])); pcms.add(q['pcm']); files.add(q['sha'])
    held['text'].update(qs | ban)
    held['pcm'].update(pcms); held['sha'].update(files)
    block.update("wicked murder stab drunk dagger curse idiot devil smoke tobacco".split())
    prev = {q['speaker'] for q in old}
    _state['locks'] = (held, block, aud, prev, people)
    return _state['locks']
