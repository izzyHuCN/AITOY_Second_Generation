"""093 B: rebuild the acoustic index from 092/voice/index.csv.

Original row order and the original 1024-piece tokenizer are the only inputs.
Emits the 7000-row bank (uint32 offsets) and a 5000-row same-version baseline.
Nothing outside 093/B is written.
"""
import csv, hashlib, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = HERE.parent
D0 = B.parents[1]
ROOT = D0.parents[3]
sys.path.insert(0, str(ROOT / "adult-recording/train-deps"))
import sentencepiece as spm

SRC = D0 / "092/voice/index.csv"
MASTER = D0 / "092/content/combined.csv"
MODEL = ROOT / "adult-recording/gpu-bases/stt_en_conformer_ctc_small/tokenizer.model"
LUT = D0 / "090/board/fw/main/bank86.h"
FROZEN = D0 / "092/board/fw/main/rank91bank.h"
EXPECT = dict(rows=7000, tokens=73756, longest=25,
             index_sha="fbbbc2bfd8f70ba5102ead73b7885503a62c426c7ade9103affe991f4bc3ea6b",
             master_sha="1d7e0085039431d082d477d68aa0b524605e4354b9cc5f72306ba1b44961b206",
             tok_sha="d9b04033136c5d0413047fe94d2f0ab6cb088d292014bb076ee1700bdac545a9")

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def norm(q):
    assert not re.search(r"\d", q), q
    return " ".join(re.sub("[^a-z']+", " ", q.lower().replace("’", "'")).split())

def arr(name, ctype, values, per=24):
    body = "".join(",".join(map(str, values[i:i + per])) + ",\n" for i in range(0, len(values), per))
    return "static const %s %s[]={\n%s};\n" % (ctype, name, body)

def build(tok, rows):
    labels, starts, links, keys = [], [0], [], set()
    for slot, r in enumerate(rows, 1):
        s = norm(r["question"])
        a = tok.encode(s)
        assert tok.decode(a) == s, (slot, s)
        assert a and 0 < min(a) and max(a) < 1024, (slot, s, min(a), max(a))
        assert len(a) <= 25, (slot, s, len(a))
        assert s not in keys, (slot, s)
        keys.add(s)
        labels.extend(a)
        starts.append(len(labels))
        links.append((slot, r["id"], r["answer_id"], s, r["sha256"]))
    return labels, starts, links

def parse_bank(text, name):
    m = re.search(r"static const uint\d+_t " + name + r"\[\]=\{(.*?)\};", text, re.S)
    assert m, name
    return [int(x) for x in m.group(1).replace("\n", "").split(",") if x.strip()]

def main():
    assert sha(SRC) == EXPECT["index_sha"], "index.csv digest"
    assert sha(MASTER) == EXPECT["master_sha"], "combined.csv digest"
    assert sha(MODEL) == EXPECT["tok_sha"], "tokenizer digest"
    tok = spm.SentencePieceProcessor(model_file=str(MODEL))
    assert len(tok) == 1024
    with SRC.open(encoding="utf-8-sig", newline="") as h:
        rows = list(csv.DictReader(h))
    assert len(rows) == EXPECT["rows"], len(rows)
    assert [int(r["slot"]) for r in rows] == list(range(1, EXPECT["rows"] + 1))
    assert all(r["answer_id"] == "A-" + r["id"] for r in rows)
    assert len({r["id"] for r in rows}) == len({r["answer_id"] for r in rows}) == EXPECT["rows"]
    assert len({r["sha256"] for r in rows}) == EXPECT["rows"]

    labels, starts, links = build(tok, rows)
    longest = max(b - a for a, b in zip(starts, starts[1:]))
    assert len(labels) == EXPECT["tokens"], len(labels)
    assert longest == EXPECT["longest"], longest
    assert starts[0] == 0 and starts[-1] == len(labels)
    assert min(labels) >= 1 and max(labels) <= 1023
    index_bytes = 2 * len(labels) + 4 * len(starts)
    assert index_bytes == 175516, index_bytes

    lut = LUT.read_text(encoding="ascii")
    tail = lut[lut.index("static const float soft83"):]
    head = "#define MAX83 %d\n" % longest
    out = B / "work"
    for tag, n in (("7000", len(rows)), ("5000", 5000)):
        ls = labels[:starts[n]]
        st = starts[:n + 1]
        assert st[-1] == len(ls)
        text = head + "#define RANK93_ROWS %d\n" % n
        text += arr("starts83", "uint32_t", st) + arr("labels83", "uint16_t", ls) + tail
        (out / ("bank%s.h" % tag)).write_text(text, encoding="ascii")

    frozen = FROZEN.read_text(encoding="ascii")
    fstarts, flabels = parse_bank(frozen, "starts83"), parse_bank(frozen, "labels83")
    same = (fstarts == starts[:5001] and flabels == labels[:starts[5000]])

    with (out / "slots.csv").open("w", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        w.writerow(("slot", "id", "answer_id", "normalized", "sha256"))
        w.writerows(links)

    meta = dict(rows=len(rows), tokens=len(labels), longest=longest,
                index_bytes=index_bytes, starts_type="uint32_t", labels_type="uint16_t",
                starts_count=len(starts), labels_count=len(labels),
                min_label=min(labels), max_label=max(labels),
                first_start=starts[0], last_start=starts[-1],
                first_over_65535=next(k for k, v in enumerate(starts) if v > 65535),
                first_start_value_over_65535=next(v for v in starts if v > 65535),
                baseline5000_matches_frozen_092=same,
                sha256=dict(index_csv=sha(SRC), master_csv=sha(MASTER), tokenizer=sha(MODEL),
                           lut_source=sha(LUT), slots_csv=sha(out / "slots.csv"),
                           bank7000=sha(out / "bank7000.h"), bank5000=sha(out / "bank5000.h")))
    (out / "index_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))

if __name__ == "__main__":
    main()