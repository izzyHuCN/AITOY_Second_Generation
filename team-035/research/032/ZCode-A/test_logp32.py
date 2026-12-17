"""Test local acoustic logp replay interface: PCM-only input -> [T,29] float32 log_softmax."""
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import logp_interface32 as L  # noqa: E402

D = HERE.parents[1]


def main():
    torch.set_num_threads(1)
    # use a real 16k mono wav from frozen 018 colleague files (path computed internally)
    wav = D / "018" / "ZCode-A" / "data" / "real_wav2_1401" / "V0351_S03.wav"
    import wave
    with wave.open(str(wav), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 16000)
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
    out = {}
    for name, ckpt in (("C_S01_1401_s200", "runs/C_S01_1401_s200.pt"),
                       ("C_S01_1401_s400", "runs/C_S01_1401_s400.pt")):
        p = HERE / ckpt
        if not p.exists():
            continue
        model, ck = L.load_x1(p)
        lp = L.acoustic_logp(model, pcm)
        lp2 = L.acoustic_logp(model, pcm)
        out[name] = {"shape": list(lp.shape), "dtype": str(lp.dtype),
                     "finite": bool(torch.isfinite(lp).all()),
                     "deterministic_equal": bool(torch.equal(lp, lp2)),
                     "sum_exp_max_err": float((lp.exp().sum(-1) - 1).abs().max()),
                     "lp_max": float(lp.max()), "lp_min": float(lp.min()),
                     "weight_sha256": ck.get("weight_sha256")}
    out["input_pcm_sha256"] = __import__("hashlib").sha256(pcm.tobytes()).hexdigest()
    out["input_pcm_samples"] = int(len(pcm))
    out["all_ok"] = all(v["finite"] and v["deterministic_equal"] and v["sum_exp_max_err"] < 1e-4
                        for k, v in out.items() if isinstance(v, dict))
    (HERE / "LOGP_INTERFACE_TEST_032.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
