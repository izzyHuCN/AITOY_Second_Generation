"""027 ZCode-A · fold streams with V0001 replacement, hold audit, X1 helpers."""
import csv
import hashlib
import io
import json
import sys
import wave
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(D / "022" / "ZCode-A"))
import train22 as T  # noqa: E402
import torch  # noqa: E402

SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
OUTER = zipfile.ZipFile(SRC / "录音.zip")
ZIP = {"S01": zipfile.ZipFile(SRC / "33f6e39befa9-5-S01.zip")}
for sp, m in (("S02", "录音/02/33f6e39befa9-5-S02.zip"),
              ("S03", "录音/03/33f6e39befa9-5-S03.zip"),
              ("S04", "录音/04/33f6e39befa9-5-S04.zip")):
    ZIP[sp] = zipfile.ZipFile(io.BytesIO(OUTER.read(m)))

REPL_PLAN = D / "026" / "Harness-A" / "V0001_REPLACEMENT_PLAN.csv"
HUMAN32 = D / "026" / "Harness-A" / "HUMAN32_RECHECK.csv"
REPL_PLAN_SHA = "5cc4eda8ddb650954d550649fc3705b320ae6ce08b4494475b04abee853abad9"
HUMAN32_SHA = "bca4da25a925f1595e8139ffc752e27e2cb84183e4a9671d86883cbabba8f1bd"
X1 = D / "zcode-training-010" / "runs" / "ctc9_X1.pt"
X1_SHA = "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82"


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def read_pcm(sp, fn):
    raw = ZIP[sp].read(fn)
    with wave.open(io.BytesIO(raw)) as w:
        return raw, np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()


try:
    import numpy as np
except Exception:
    pass


def replacement_rows():
    if sha_file(REPL_PLAN) != REPL_PLAN_SHA:
        raise SystemExit("replacement plan sha mismatch")
    if sha_file(HUMAN32) != HUMAN32_SHA:
        raise SystemExit("human32 sha mismatch")
    plan = csvrows(REPL_PLAN)
    corpus = {r["id"]: r for r in csvrows(Path("<SG>/public-handoff-2000/corpus/recording_2000.csv"))}
    ids = {r["replacement_P"] for r in plan} | {r["replacement_K"] for r in plan}
    assert ids == {"V0001__spk015__natural", "V0001__spk015__fast"}, ids
    out = {}
    for rid in ids:
        V, spk, mode = rid.split("__")
        wav = D / "zcode-synth-004" / "wav" / spk / f"{V}__{mode}.wav"
        if not wav.exists():
            raise SystemExit(f"replacement audio missing {wav}")
        with wave.open(str(wav), "rb") as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 16000)
        text = corpus[V]["question"]
        out[rid] = {"id": rid, "text": text, "wav": str(wav), "file_sha256": sha_file(wav),
                    "hash_kind": "file", "pcm": sha_file(wav) and hashlib.sha256(
                        np.frombuffer(open_wav_pcm(wav), dtype="<i2").tobytes()).hexdigest()}
        # verify text matches V0001 index
    return plan, out


def open_wav_pcm(path):
    with wave.open(str(path), "rb") as w:
        return w.readframes(w.getnframes())


def build_streams(sp, seed, steps=400, original=False):
    """Build 400-step streams via train22.build_fold, then apply V0001 replacement."""
    if sha_file(X1) != X1_SHA:
        raise SystemExit("X1 sha mismatch")
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = T.loader5.CleanLoader(pipe)
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = T.local_pool()
    streams = T.build_fold(sp, seed, steps, old, new, local)
    if original:
        return streams, {"replaced_units": 0}
    plan, repl = replacement_rows()
    units = {(int(r["step"])): r for r in plan
             if int(r["seed"]) == int(seed) and int(r["step"]) <= steps}
    applied = []
    for s in streams:
        step = s["step"]
        if step not in units:
            continue
        r = units[step]
        assert int(r["slot_0based"]) == 15
        use = s["pair_meta"][0]["use"]
        assert s["pair_meta"][0]["V"] == "V0001"
        if use == "P":
            assert r["current_P"] == "V0001"
            newrow = repl[r["replacement_P"]]
        else:
            assert r["current_K"] == "V0001__spk180__natural"
            assert s["krows"][0]["id"] == r["current_K"], (s["krows"][0]["id"], r["current_K"])
            newrow = repl[r["replacement_K"]]
        assert newrow["text"] == s["pair"][0]["text"]
        s["pair"][0] = newrow
        s["rows"][15] = newrow
        s["pair_meta"][0]["pcm"] = newrow["pcm"]
        s["pair_meta"][0]["replaced"] = True
        s["pair_meta"][0]["replacement_id"] = newrow["id"]
        s["krows"][0] = repl[r["replacement_K"]]
        applied.append({"step": step, "slot": 15, "use": use,
                        "old_pcm": r["replacement_P"] if use == "P" else r["replacement_K"],
                        "new_id": newrow["id"], "new_pcm": newrow["pcm"]})
    if len(applied) != len(units):
        raise SystemExit(f"replacement count {len(applied)} != {len(units)}")
    return streams, {"replaced_units": len(applied), "applied": applied}


def human32_audit():
    rows = csvrows(HUMAN32)
    cand = {r["id"]: r for r in csvrows(D / "018_录音预审" / "train_candidate.csv")}
    dev = {r["id"]: r for r in csvrows(D / "018_录音预审" / "dev.csv")}
    allr = {**cand, **dev}
    bad = []
    holds = []
    for r in rows:
        x = allr.get(r["id"])
        if not x or x["speaker"] != r["speaker"]:
            bad.append({"id": r["id"], "issue": "missing_or_speaker"})
            continue
        raw, pcm = read_pcm(r["speaker"], x["file"])
        if hashlib.sha256(raw).hexdigest() != r["sha_record"] or x["sha256"] != r["sha_record"]:
            bad.append({"id": r["id"], "issue": "sha_record_mismatch"})
        if hashlib.sha256(pcm.tobytes()).hexdigest() != x["pcm_sha256"]:
            bad.append({"id": r["id"], "issue": "pcm_sha_mismatch"})
        if r["status"] != "content_only" and r["status"] != "candidate_after_qc":
            holds.append({"id": r["id"], "speaker": r["speaker"], "status": r["status"],
                          "pcm_sha256": x["pcm_sha256"]})
    return {"n": len(rows), "bad_sha": bad, "not_approved": holds,
            "holds_pcm": {h["pcm_sha256"] for h in holds}}
