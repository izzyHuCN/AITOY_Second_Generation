"""035 ZCode-A · common helpers: F20000 parent audit/replay, 032 C stream training,
same chosen-feature K32 evaluation, independent 035 cache."""
import copy
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
Q = D / "034_总控验收"
for _p in (str(D / "034" / "ZCode-A"), str(D / "033" / "ZCode-A"),
           str(D / "032" / "ZCode-A")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import common34 as C34  # noqa: E402

T22 = C34.T22
T31 = C34.T31
T32 = C34.T32
U32 = C34.U32
C33 = C34.C33
CORE = C34.CORE
PIPE_HASH = C34.PIPE_HASH
F20000_PATH = D / "034" / "ZCode-B" / "results" / "cloud" / "run" / "f20000.pt"
F20000_FILE_SHA = "521d3eb8ce053b0aee84e6499d2ef6fb22661518f3487476b9febbd56be6bee0"
F20000_STATE_SHA = "6466e7f6918ea97094b25900b7c24126a1d60917278f3780a241974776d05290"
F20000_MANIFEST_SHA = "2bb23feac7f4b114cc65215df69130b32dffdfd18bac260b9396dcb7179d646f"
FOLDS = ("S01", "S02", "S03", "S04")


def sha_file(p):
    return C34.sha_file(p)


def jl(p):
    return C34.jl(p)


def csvrows(p):
    return C34.csvrows(p)


def weight_sha(model):
    return T22.weight_sha(model)


def build_narrow():
    return C34.build_narrow()


def load_f20000():
    if sha_file(F20000_PATH) != F20000_FILE_SHA:
        raise SystemExit("F20000 file sha mismatch")
    ck = torch.load(str(F20000_PATH), map_location="cpu", weights_only=True)
    m = build_narrow()
    m.load_state_dict(ck["model"], strict=True)
    if weight_sha(m) != F20000_STATE_SHA:
        raise SystemExit("F20000 state sha mismatch")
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


def metrics(rows):
    return C34.metrics(rows)


def ordered_records(rows):
    return C34.ordered_records(rows)


def build_c_stream(speaker, seed, steps, cache_dir):
    return C34.build_c_stream(speaker, seed, steps, cache_dir)


def verify_same_as_032c(streams, ld, speaker, seed, steps):
    return C34.verify_same_as_032c(streams, ld, speaker, seed, steps)


def combined_loss35(net, groups, ld, device, pw, three_way, letter_acc):
    return C34.combined_loss34(net, groups, ld, device, pw, three_way, letter_acc)


def eval_items():
    return C34.eval_items()
