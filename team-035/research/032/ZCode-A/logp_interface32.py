"""032 ZCode-A · local acoustic logp replay interface (no metadata/truth input).

Usage:
  python logp_interface32.py --ckpt runs/C_S02_1401_s400.pt --wav <16k mono wav> --out out.npy
  from logp_interface32 import acoustic_logp, load_x1
  lp = acoustic_logp(model, pcm_int16)   # torch.float32 [T,29] log_softmax

Preprocessing is the frozen chosen policy: wide(0.005) iff recommend trigger and
peak<0.04 else cfg0(0.02). Only PCM is accepted; no id/speaker/set/truth/context.
"""
import argparse
import copy
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(D / "027" / "ZCode-A"))
import eval27 as E27  # noqa: E402

E23 = E27.E23
core = E23.core
E24 = E27.E24


def load_x1(ckpt):
    model, ck = E24.strict_load(str(ckpt), "cpu")
    model.eval()
    return model, ck


def chosen_feature(pcm):
    cfg0 = core.cfg
    if cfg0["trim"]["abs_floor_rms"] != 0.02:
        raise SystemExit("unexpected cfg0 floor")
    wide = copy.deepcopy(cfg0)
    wide["trim"]["abs_floor_rms"] = 0.005
    _, info = E23.recommend(pcm, cfg0, core.P7)
    trigger = bool(info.get("trigger"))
    peak = float(info.get("peak", 0.0))
    peak04 = trigger and peak < 0.04
    cfg = wide if peak04 else cfg0
    feat = core.P7.process(pcm, cfg)["feat"]
    return feat, {"trigger": int(trigger), "peak": peak, "peak04": int(peak04),
                  "config_floor": 0.005 if peak04 else 0.02}


def acoustic_logp(model, pcm):
    feat, _ = chosen_feature(np.asarray(pcm, dtype=np.int16).copy())
    with torch.no_grad():
        return E27.forward(model, feat).detach().cpu().float()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--wav", default=None)
    ap.add_argument("--pcm-npy", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    torch.set_num_threads(1)
    model, ck = load_x1(args.ckpt)
    if args.wav:
        import wave
        with wave.open(args.wav, "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 16000):
                raise SystemExit("expect 16k mono s16 wav")
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
    elif args.pcm_npy:
        pcm = np.load(args.pcm_npy).astype(np.int16)
    else:
        raise SystemExit("provide --wav or --pcm-npy")
    lp = acoustic_logp(model, pcm)
    np.save(args.out, lp.numpy())
    print(json_out := __import__("json").dumps(
        {"ckpt": args.ckpt, "weight_sha256": ck.get("weight_sha256"), "shape": list(lp.shape),
         "dtype": "float32", "finite": bool(torch.isfinite(lp).all()), "out": args.out}))


if __name__ == "__main__":
    main()
