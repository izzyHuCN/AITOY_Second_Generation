"""034 ZCode-A · confirm 032 C and this round use the length-aware padded-batch model:
batched-with-lengths vs single-utterance logits match; verify model2/train32/train34
paths pass lengths; report trainable slots and real loss frames from streams."""
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common34 as C  # noqa: E402


def main():
    torch.set_num_threads(1)
    problems = []
    # code-level confirmation
    m2 = (C.D / "013" / "ZCode-A" / "trainpkg_v3" / "model2.py").read_text(encoding="utf-8")
    t32 = (C.D / "032" / "ZCode-A" / "train32.py").read_text(encoding="utf-8")
    t34 = (HERE / "train34.py").read_text(encoding="utf-8")
    c34 = (HERE / "common34.py").read_text(encoding="utf-8")
    code_checks = {
        "model2_uses_pack_padded_sequence": "pack_padded_sequence" in m2 and
                                            "pad_packed_sequence" in m2,
        "model2_masks_conv_padding": "y = y * m" in m2,
        "train32_passes_lengths": "lengths=lens" in t32 and "net(x" in t32 and
                                  "combined_source_loss" in (C.D / "032" / "ZCode-A" / "train32.py").read_text(encoding="utf-8"),
        "train34_uses_common_combined_loss_with_lengths": "combined_loss34" in t34 and
                                                           "net(x.to(device), lengths=lens)" in c34,
        "model2_sha256": C.sha_file(C.D / "013" / "ZCode-A" / "trainpkg_v3" / "model2.py"),
        "train32_sha256": C.sha_file(C.D / "032" / "ZCode-A" / "train32.py"),
        "train34_sha256": C.sha_file(HERE / "train34.py"),
        "common34_sha256": C.sha_file(HERE / "common34.py"),
    }
    for k in ("model2_uses_pack_padded_sequence", "model2_masks_conv_padding",
              "train32_passes_lengths", "train34_uses_common_combined_loss_with_lengths"):
        if not code_checks[k]:
            problems.append({"issue": k})
    # feature samples of different lengths
    ev = sorted((HERE / "evalcache").glob("*.npy"))
    feats = []
    for p in ev:
        a = np.load(p)
        if a.ndim == 2 and a.shape[1] == 40:
            feats.append((p.name, torch.tensor(a, dtype=torch.float32)))
        if len(feats) >= 6 and len({int(f[1].shape[0]) for f in feats}) >= 2:
            break
    feats = sorted(feats, key=lambda x: int(x[1].shape[0]))
    f_small = feats[0][1]
    f_large = feats[-1][1]
    if int(f_small.shape[0]) == int(f_large.shape[0]):
        f_large = torch.cat([f_large, torch.randn(37, 40) * 0.1], 0)
    lens = [int(f_small.shape[0]), int(f_large.shape[0])]
    Tmax = max(lens)
    x = torch.zeros(2, 40, Tmax)
    x[0, :, :lens[0]] = f_small.transpose(0, 1)
    x[1, :, :lens[1]] = f_large.transpose(0, 1)
    # models: F5000 raw and 032 C s400 (S02)
    models = {}
    f5, _ = C.load_f5000(); f5.eval(); models["F5000_raw"] = f5
    c32 = C.build_narrow()
    C.load_checkpoint(C.D / "032" / "ZCode-A" / "runs" / "C_S02_1401_s400.pt", c32)
    models["C032_S02_s400"] = c32
    res = {}
    for name, model in models.items():
        with torch.no_grad():
            batched_len = model(x, lengths=lens)
            batched_nolen = model(x, lengths=None)
            single = [model(f.transpose(0, 1).unsqueeze(0))[0] for f in (f_small, f_large)]
        d_len = []
        d_nolen = []
        shape_ok = []
        for i, f in enumerate((f_small, f_large)):
            L = model.conv_len(int(f.shape[0]))
            shape_ok.append(int(batched_len.shape[1]) >= L and int(single[i].shape[0]) == L)
            d_len.append(float((batched_len[i, :L] - single[i][:L]).abs().max()))
            d_nolen.append(float((batched_nolen[i, :L] - single[i][:L]).abs().max()))
        res[name] = {"lengths": lens, "Tmax": Tmax,
                     "batched_with_lengths_max_abs_logit_diff": max(d_len),
                     "batched_without_lengths_max_abs_logit_diff": max(d_nolen),
                     "single_output_frames": [int(s.shape[0]) for s in single],
                     "expected_conv_len": [model.conv_len(t) for t in lens],
                     "shape_ok": all(shape_ok),
                     "with_lengths_exact_or_1e-5": max(d_len) < 1e-5}
        if not res[name]["shape_ok"] or not res[name]["with_lengths_exact_or_1e-5"]:
            problems.append({"issue": "length_aware_test", "model": name, "res": res[name]})
    # trainable slots / real loss frames from 032 C logs (same stream this round) per fold
    fold_frames = {}
    for sp in ("S01", "S02", "S03", "S04"):
        ev = [x for x in C.jl(C.D / "032" / "ZCode-A" / "logs" / f"C_{sp}_1401.jsonl")
              if x.get("event") == "step"]
        total_frames = sum(sum(int(v) for v in x["frames_by_source"].values()) for x in ev)
        src_tot = {k: sum(int(x["frames_by_source"][k]) for x in ev)
                   for k in ("old", "synth", "pair", "new")}
        fold_frames[sp] = {"steps": len(ev), "slots_total": len(ev) * 21,
                           "loss_frames_total": total_frames,
                           "frames_by_source_total": src_tot,
                           "pair_weight_steps": len([x for x in ev if x.get("pair_weight") is not None])}
    out = {"task": "034 ZCode-A", "kind": "test_length_aware",
           "code_checks": code_checks, "batched_vs_single": res,
           "trainable_slots_and_loss_frames_032C_stream": fold_frames,
           "problems": problems, "all_ok": not problems}
    (HERE / "TEST_LENGTH_AWARE_034.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems, "code": code_checks,
                      "batched": {k: {q: v[q] for q in
                                      ("batched_with_lengths_max_abs_logit_diff",
                                       "batched_without_lengths_max_abs_logit_diff",
                                       "with_lengths_exact_or_1e-5")} for k, v in res.items()},
                      "frames": {k: v["loss_frames_total"] for k, v in fold_frames.items()}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
