"""Calibrate full-phrase (prefix+title) acoustic spotting with coverage checks."""
import ctypes as C, json, sys
from pathlib import Path
import numpy as np

ROOT = Path(r"C:\AITOY_NEW\Second_Generation")
sys.path.insert(0, str(ROOT / "english"))
from engines import Engines, read_wav
from holiday_dialogue import HolidayDialogue, request_frame
from media_names import score_title, title_key
from router import normalize

CARD = ROOT / "production_library/user-test-011"
CAPS = ROOT / "english/output/asr-captures/89373eaf03bc4c03b85b675aa6999177"
RESULT = ROOT / "transition-20261117/en-asr-013/decoder-research/full-phrase-experiment-001/RESULT.json"

dialogue = HolidayDialogue(CARD)
names = dialogue.media_names
entries = names.entries

def frame_kind(core, raw):
    if core.startswith(("read", "tell")) or "story" in raw.split()[:4]:
        return "story"
    return None

engine = Engines(profile="compiled_e12_v1")
def score(text):
    box = (C.c_double * 3)()
    rc = engine.dll.host_score_phrase(text.encode("ascii"), box)
    return None if rc else (box[0], int(box[1]), int(box[2]))

def phrase_for(call, raw):
    body = raw
    if body.startswith("play "):
        return "play " + call
    if body.startswith("read "):
        return "read " + call
    if body.startswith("tell me "):
        return "tell me " + call
    return call

rows = [r for r in json.loads(RESULT.read_text(encoding="utf8"))["results"] if r["kind"] == "historical_user"]
report = []
for row in rows:
    path = CAPS / row["input"]
    pcm = read_wav(path)
    raw, meta = engine.asr(pcm)
    T = int(meta["output_frames"])
    core, _ = request_frame(normalize(raw))
    kind = frame_kind(core, normalize(raw))
    cands = []
    for e in entries:
        if kind and e["kind"] != kind:
            continue
        s = max(score_title(normalize(core), a, False) for a in e["aliases"])
        cands.append((s, e))
    cands.sort(key=lambda p: p[0], reverse=True)
    shortlist = cands[:6]
    greedy = score(raw)
    scored = []
    for text_score, e in shortlist:
        ph = phrase_for(e["call_name"], normalize(raw))
        s = score(ph)
        if not s:
            continue
        sc, st, en = s
        scored.append(dict(identity=f"{e['kind']}:{e['id']}", call=e["call_name"], text=round(text_score, 3),
                           phrase=ph, score=round(sc, 2), span=[st, en], T=T,
                           per_frame=round(sc / max(1, T), 3),
                           cover_start=round(st / max(1, T), 2), cover_end=round(en / max(1, T), 2)))
    scored.sort(key=lambda r: r["score"], reverse=True)
    expected = row.get("expected_identity")
    rank = next((i + 1 for i, r in enumerate(scored) if r["identity"] == expected), None)
    report.append(dict(file=row["input"], raw=raw, expected=expected, kind=kind, T=T,
                       greedy=dict(score=round(greedy[0], 2), span=list(greedy[1:])) if greedy else None,
                       rank=rank, scored=scored))
    print(f"\n{row['input']} raw={raw!r} expected={expected} kind={kind} T={T}")
    print(f"   greedy score={greedy[0]:.1f} span={greedy[1]}-{greedy[2]}")
    for r in scored[:5]:
        mark = "<==" if r["identity"] == expected else ""
        print(f"   {r['identity']:10s} {r['phrase']:28s} score={r['score']:9.1f} pf={r['per_frame']:7.3f} "
              f"span={r['span'][0]:3d}-{r['span'][1]:3d} cover={r['cover_start']:.2f}-{r['cover_end']:.2f} text={r['text']:.2f} {mark}")
(Path(__file__).parent / "spot_full.json").write_text(json.dumps(report, indent=1), encoding="utf8")
engine.close()
