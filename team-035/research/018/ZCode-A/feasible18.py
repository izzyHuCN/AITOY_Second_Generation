"""018 ZCode-A · feasibility of every paired sample under the frozen P7 front end.

A row is trainable only if conv_len(T) >= chars + adjacent_repeats. Quiet or
short recordings can pass technical QC yet become infeasible after P7 trimming;
using them silently would drop a slot from one step and break the 21-position
equality between arms. So every pair is checked here, and the plan is built from
the feasible set only.
"""
import hashlib
import io
import json
import sys
import wave
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
for _p in (str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ctcscore  # noqa: E402
import pipeline7 as P7  # noqa: E402

SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
ZIP = {"S01": zipfile.ZipFile(SRC / "33f6e39befa9-5-S01.zip")}
OUTER = zipfile.ZipFile(SRC / "录音.zip")
for sp, m in (("S02", "录音/02/33f6e39befa9-5-S02.zip"), ("S03", "录音/03/33f6e39befa9-5-S03.zip")):
    ZIP[sp] = zipfile.ZipFile(io.BytesIO(OUTER.read(m)))


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def read_bytes_wav(raw):
    with wave.open(io.BytesIO(raw)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()


def conv_len(n, s1=2, s2=1):
    n = (n + s1 - 1) // s1 if s1 > 1 else n
    return (n + s2 - 1) // s2 if s2 > 1 else n


def margin(pcm, text, pipe):
    feat = P7.process(pcm, pipe)["feat"]
    T = int(feat.shape[0])
    lab = ctcscore.encode(text)
    need = len(lab) + ctcscore.label_repeats(lab)
    return conv_len(T) - need, T, need


def main():
    pairs = jsonl(HERE / "pairs_pass_018.jsonl")
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    keep, drop = [], []
    for p in pairs:
        sp, fn = p["real_member"].split(":", 1)
        real = read_bytes_wav(ZIP[sp].read(fn))
        mr, tr, needr = margin(real, p["text"], pipe)
        with wave.open(p["synth_path"], "rb") as w:
            syn = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
        ms, ts, needs = margin(syn, p["text"], pipe)
        row = {**p, "real_margin": mr, "real_frames": tr, "need": needr,
               "synth_margin": ms, "synth_frames": ts}
        (keep if min(mr, ms) >= 0 else drop).append(row)
    out = {"task": "018 ZCode-A", "kind": "feasibility", "pairs": len(pairs),
           "feasible": len(keep), "infeasible": len(drop),
           "drop": [{"V": x["V"], "speaker": x["speaker"], "real_margin": x["real_margin"],
                     "synth_margin": x["synth_margin"]} for x in drop],
           "min_real_margin": min((x["real_margin"] for x in keep), default=None),
           "min_synth_margin": min((x["synth_margin"] for x in keep), default=None)}
    (HERE / "FEASIBLE_PASS.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    with (HERE / "pairs_final_018.jsonl").open("w", encoding="utf-8") as f:
        for x in keep:
            f.write(json.dumps({k: x[k] for k in ("V", "speaker", "intent", "text", "real_member",
                                                  "real_file", "real_file_sha256", "real_pcm_sha256",
                                                  "synth_id", "synth_path", "synth_file_sha256",
                                                  "synth_pcm_sha256", "synth_mode", "synth_source",
                                                  "real_margin", "synth_margin")},
                               ensure_ascii=False) + "\n")
    print(json.dumps({k: out[k] for k in ("pairs", "feasible", "infeasible", "min_real_margin",
                                          "min_synth_margin", "drop")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
