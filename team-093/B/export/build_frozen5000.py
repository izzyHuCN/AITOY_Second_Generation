"""093 B: second pass. Emit the frozen-092 5000 library (090 source) as a generator check."""
import csv, hashlib, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
B = HERE.parent
D0 = B.parents[1]
ROOT = D0.parents[3]
sys.path.insert(0, str(ROOT / "adult-recording/train-deps"))
import sentencepiece as spm
from build_index import arr, norm, parse_bank, sha, LUT, FROZEN, MODEL

SRC090 = D0 / "090/voice/index.csv"
src090_sha = sha(SRC090)
tok = spm.SentencePieceProcessor(model_file=str(MODEL))
assert len(tok) == 1024
with SRC090.open(encoding="utf-8-sig", newline="") as h:
    rows = list(csv.DictReader(h))
assert len(rows) == 5000, len(rows)
labels, starts, keys = [], [0], set()
for slot, r in enumerate(rows, 1):
    s = norm(r["question"])
    a = tok.encode(s)
    assert tok.decode(a) == s and a and 0 < min(a) and max(a) < 1024 and len(a) < 64 and s not in keys
    keys.add(s)
    labels.extend(a)
    starts.append(len(labels))
longest = max(b - a for a, b in zip(starts, starts[1:]))
lut = LUT.read_text(encoding="ascii")
tail = lut[lut.index("static const float soft83"):]
text = "#define MAX83 %d\n#define RANK93_ROWS 5000\n" % longest
text += arr("starts83", "uint32_t", starts) + arr("labels83", "uint16_t", labels) + tail
(HERE / "bank5000frozen.h").write_text(text, encoding="ascii")
frozen = FROZEN.read_text(encoding="ascii")
fs, fl = parse_bank(frozen, "starts83"), parse_bank(frozen, "labels83")
res = dict(src="090/voice/index.csv", src_sha=src090_sha, rows=len(rows), tokens=len(labels),
           longest=longest, frozen_starts=len(fs), frozen_labels=len(fl),
           starts_equal=fs == starts, labels_equal=fl == labels,
           first_starts_diff=None if fs == starts else next(k for k, (x, y) in enumerate(zip(fs, starts)) if x != y),
           first_labels_diff=None if fl == labels else next(k for k, (x, y) in enumerate(zip(fl, labels)) if x != y),
           bank_sha=sha(HERE / "bank5000frozen.h"))
print(json.dumps(res, indent=2))