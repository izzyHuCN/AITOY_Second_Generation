"""034 ZCode-A · common helpers for F5000 audit, C-stream length-aware training and K32 eval."""
import copy
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
Q = D / "033_总控验收"
for _p in (str(D / "033" / "ZCode-A"), str(D / "032" / "ZCode-A"),
           str(D / "031" / "ZCode-A"), str(D / "022" / "ZCode-A"),
           str(D / "027" / "ZCode-A"), str(D / "032_总控验收" / "public33"),
           str(D.parents[1] / "handoff" / "zcode-ctc")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import common33 as C33  # noqa: E402
import unified032 as U32  # noqa: E402

T22 = C33.T22
T31 = C33.T31
T32 = C33.T32
CORE = U32.core
PIPE_HASH = "06ba6c1b4ce7c054"
F5000_PATH = D / "033" / "ZCode-B" / "results" / "cloud" / "run" / "f5000.pt"
F5000_FILE_SHA = "a45a2ca9888173f2d94647e04ae5af494dfc9b47ecdd979cb853e8b6b39c8b8f"
F5000_WEIGHT_SHA = "99ba58f9f2cef8fa0492ac05acec24506a0df19046ad02afd045a905c763e630"
F5000_MANIFEST_SHA = "2bb23feac7f4b114cc65215df69130b32dffdfd18bac260b9396dcb7179d646f"
FOLDS = ("S01", "S02", "S03", "S04")


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def weight_sha(model):
    return T22.weight_sha(model)


def build_narrow():
    return T22.M.build("x1_109k")


def load_f5000():
    if sha_file(F5000_PATH) != F5000_FILE_SHA:
        raise SystemExit("F5000 file sha mismatch")
    ck = torch.load(str(F5000_PATH), map_location="cpu", weights_only=True)
    m = build_narrow()
    m.load_state_dict(ck["model"], strict=True)
    if weight_sha(m) != F5000_WEIGHT_SHA:
        raise SystemExit("F5000 weight sha mismatch")
    return m, ck


def load_checkpoint(path, model):
    ck = torch.load(str(path), map_location="cpu", weights_only=True)
    model.load_state_dict(ck["model"], strict=True)
    if ck.get("weight_sha256") != weight_sha(model):
        raise SystemExit(f"checkpoint weight sha mismatch {path}")
    model.eval()
    return ck


def feature_for(pcm, cfg0, wide, P7):
    _, info = U32.E23.recommend(pcm, cfg0, P7)
    trigger = bool(info.get("trigger"))
    peak = float(info.get("peak", 0.0))
    peak04 = trigger and peak < 0.04
    cfg = wide if peak04 else cfg0
    cache_dir = HERE / "evalcache"
    cache_dir.mkdir(exist_ok=True)
    key = hashlib.sha256(pcm.tobytes()).hexdigest() + f"__{cfg0['param_hash']}__{cfg['trim']['abs_floor_rms']}"
    p = cache_dir / (key + ".npy")
    if p.exists():
        feat = torch.from_numpy(np.load(p))
    else:
        feat = P7.process(pcm, cfg)["feat"]
        tmp = cache_dir / (key + ".tmp.npy")
        np.save(tmp, feat.detach().cpu().numpy().astype(np.float32))
        tmp.replace(p)
    return feat, peak04, peak, int(trigger)


def metrics(rows, weak_key=None):
    def eq(v):
        return str(v) == "1"
    actions = Counter(str(x["new"]) for x in rows)
    frames = sum(int(x["Tlog"]) for x in rows)
    letters = sum(int(x["letter_letters"]) for x in rows)
    nonblank = sum(int(x["letter_nonblank"]) for x in rows)
    space = sum(int(x["letter_space"]) for x in rows)
    utt_letter = sum(int(x["utts_with_letter"]) for x in rows)
    return {
        "n": len(rows), "exact": sum(eq(x["exact"]) for x in rows),
        "equiv": sum(eq(x["equiv"]) for x in rows), "top3": sum(eq(x["top3"]) for x in rows),
        "confirm": actions.get("confirm", 0),
        "confirm_ok": sum(x["new"] == "confirm" and eq(x["equiv"]) for x in rows),
        "confirm_err": sum(x["new"] == "confirm" and str(x["equiv"]) == "0" for x in rows),
        "confirm_err_q": sum(x["new"] == "confirm" and not eq(x["equiv"]) for x in rows),
        "actions": dict(sorted(actions.items())),
        "retry": actions.get("retry", 0), "check": actions.get("neutral_check", 0),
        "letter": {"frames": frames, "letters": letters, "nonblank": nonblank, "space": space,
                   "letter_frame_rate": round(letters / frames, 6) if frames else 0.0,
                   "nonblank_frame_rate": round(nonblank / frames, 6) if frames else 0.0,
                   "utt_with_letter_rate": round(utt_letter / len(rows), 6) if rows else 0.0},
    }


def ordered_records(rows):
    ordered = []
    for i, r in enumerate(rows):
        kind = "pair" if i in (15, 16) else ("old" if i < 9 else ("synth" if i < 15 else "new"))
        ordered.append([kind, r["id"], T22.ld_pcm(r), r.get("speaker", "")])
    digest = hashlib.sha256(json.dumps(ordered, separators=(",", ":")).encode()).hexdigest()
    return ordered, digest


def build_c_stream(speaker, seed, steps, cache_dir):
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    assert pipe["param_hash"] == PIPE_HASH
    ld = T22.loader5.CleanLoader(pipe, cache_dir=str(cache_dir))
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = T22.local_pool()
    base = T22.build_fold(speaker, seed, steps, old, new, local)
    pools = T31.build_speaker_pools(old, new, speaker, seed)
    bal_streams, bal_stats, _ = T31.apply_balanced(base, pools, seed, steps)
    schedule, synth_stats = T32.build_synth_schedule(steps, seed)
    c_streams, _ = T32.apply_no_tail(bal_streams, schedule)
    return ld, pipe, c_streams, bal_stats, synth_stats


def verify_same_as_032c(streams, ld, speaker, seed, steps):
    p = D / "032" / "ZCode-A" / "logs" / f"C_{speaker}_{seed}.jsonl"
    ev = jl(p)
    st = [x for x in ev if x.get("event") == "step"]
    if len(st) != steps:
        raise SystemExit(f"032 C log steps {len(st)} != {steps}")
    mismatch = 0
    for s, ref in zip(streams, st):
        if int(ref["step"]) != int(s["step"]):
            raise SystemExit("step order mismatch")
        _, dig = ordered_records(s["rows"])
        if dig != ref["batch_digest"]:
            mismatch += 1
        kf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["krows"])
        mf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["pair"])
        wnum, wden = min(kf, mf), mf
        if wnum != int(ref["pair_weight_num"]) or wden != int(ref["pair_weight_den"]):
            mismatch += 1
    if mismatch:
        raise SystemExit(f"032 C stream mismatch count={mismatch}")
    h = hashlib.sha256()
    for s in streams:
        _, dig = ordered_records(s["rows"])
        h.update(dig.encode())
    return {"same_as_032C": True, "steps_checked": steps, "mismatch": 0,
            "source_log": str(p), "source_log_sha256": sha_file(p),
            "stream_digest": h.hexdigest()}


def combined_loss34(net, groups, ld, device, pw, three_way, letter_acc):
    items = []
    trainable = 0
    skipped = 0
    for kind, rs in groups:
        w = pw if kind == "pair" else 1.0
        cnt = 0
        for r in rs:
            f = T22.feat_of(r, ld)
            lab = T22.ctcscore.encode(r["text"])
            if not lab:
                skipped += 1
                continue
            T = int(f.shape[0])
            L = net.conv_len(T)
            three_way["len_checks"] += 1
            if L != T22.conv_len(T) or L != (T + 1) // 2:
                three_way["mismatches"] += 1
                raise SystemExit(f"conv_len mismatch T={T} model={L} ref={T22.conv_len(T)}")
            if L < len(lab) + T22.ctcscore.label_repeats(lab):
                skipped += 1
                continue
            items.append((kind, f, lab, T, w))
            cnt += 1
            trainable += 1
        if cnt == 0:
            raise SystemExit(f"{kind} not trainable")
    Tmax = max(it[3] for it in items)
    x = torch.zeros(len(items), 40, Tmax)
    for j, it in enumerate(items):
        x[j, :, :it[3]] = it[1].transpose(0, 1)
    lens = [it[3] for it in items]
    logits = net(x.to(device), lengths=lens)
    Lmax_expected = net.conv_len(Tmax)
    three_way["logits_checks"] += 1
    if int(logits.shape[1]) != Lmax_expected or int(logits.shape[2]) != 29:
        three_way["mismatches"] += 1
        raise SystemExit(f"logits shape {tuple(logits.shape)} != expected T={Lmax_expected} V=29")
    total = 0.0
    frames = Counter()
    lt_tot = Counter()
    for j, (kind, f, lab, T, w) in enumerate(items):
        L = net.conv_len(T)
        three_way["ctc_length_checks"] += 1
        if L != T22.conv_len(T) or int(logits.shape[1]) < L:
            three_way["mismatches"] += 1
            raise SystemExit(f"CTC logits length mismatch item T={T} L={L} logitsT={logits.shape[1]}")
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        l = torch.nn.functional.ctc_loss(
            lp, torch.tensor([lab], device=device), torch.tensor([L], device=device),
            torch.tensor([len(lab)], device=device), blank=0, reduction="sum", zero_infinity=False)
        total = total + l * w
        frames[kind] += L
        seq = logits[j, :L].detach().argmax(-1)
        nb = int((seq != 0).sum())
        sp = int((seq == 1).sum())
        lt = int((seq >= 2).sum())
        lt_tot["frames"] += L
        lt_tot["nonblank"] += nb
        lt_tot["space"] += sp
        lt_tot["letters"] += lt
        lt_tot["utts"] += 1
        if lt > 0:
            lt_tot["utts_with_letter"] += 1
    ft = lt_tot["frames"]
    stats = {
        "train_items": len(items), "skipped_items": skipped, "train_frames": ft,
        "train_letter_frame_rate": round(lt_tot["letters"] / ft, 6),
        "train_nonblank_frame_rate": round(lt_tot["nonblank"] / ft, 6),
        "train_blank_frame_rate": round(1 - lt_tot["nonblank"] / ft, 6),
        "train_space_frame_rate": round(lt_tot["space"] / ft, 6),
        "train_utt_with_letter_rate": round(lt_tot["utts_with_letter"] / lt_tot["utts"], 6),
    }
    for k in ("frames", "nonblank", "space", "letters", "utts", "utts_with_letter"):
        letter_acc[k] += lt_tot[k]
    return total, dict(frames), stats, trainable, skipped


def eval_items():
    """Per-fold items: 200 target + 214 regression."""
    out = {}
    for sp in FOLDS:
        out[sp] = U32.E27.human_items(sp) + U32.E24._sets_regression()
    return out
