"""024 ZCode-A · widening validation on real training features."""
import json
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(HERE))
import train24 as W  # noqa: E402
import widen24  # noqa: E402

T = W.T


def main():
    torch.set_num_threads(1)
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = T.loader5.CleanLoader(pipe)
    ld.memos = {}
    old, new = ld.target_old(), ld.new200()
    local = T.local_pool()
    streams = T.build_fold("S04", 1401, 2, old, new, local)
    rows = streams[0]["rows"]
    feats = [T.feat_of(r, ld) for r in rows]
    lengths = [int(f.shape[0]) for f in feats]
    src = W.load_x1_strict()
    src.eval()
    dst = widen24.build_candidate(src, T.M, 1401)
    dst.eval()
    out = {"task": "024 ZCode-A", "kind": "validate_widen", "seed": 1401,
           "src_params": sum(p.numel() for p in src.parameters()),
           "dst_params": sum(p.numel() for p in dst.parameters()),
           "lengths": lengths}

    def cmp(a, b, n):
        d = (a[:n] - b[:n]).abs()
        return {"max_abs": float(d.max()), "finite": bool(torch.isfinite(a[:n]).all()),
                "argmax_same": bool(torch.equal(a[:n].argmax(-1), b[:n].argmax(-1)))}

    singles = []
    with torch.no_grad():
        for i in (0, 1, 5, 10, 16):
            x = feats[i].T.unsqueeze(0)
            a = src(x)[0]
            b = dst(x)[0]
            r = cmp(a, b, a.shape[0])
            r.update({"idx": i, "T": lengths[i]})
            singles.append(r)
    # variable-length batch of 6 real utterances with different lengths
    idxs = [0, 1, 5, 10, 16, 20]
    Tmax = max(lengths[i] for i in idxs)
    xb = torch.zeros(len(idxs), 40, Tmax)
    for j, i in enumerate(idxs):
        xb[j, :, :lengths[i]] = feats[i].T
    lens = [lengths[i] for i in idxs]
    with torch.no_grad():
        a = src(xb, lens)
        b = dst(xb, lens)
    batch = {"n": len(idxs), "lengths": lens,
             "max_abs": 0.0, "finite": True, "argmax_same": True, "per_item": []}
    for j, i in enumerate(idxs):
        L = (lengths[i] + 1) // 2
        d = (a[j, :L] - b[j, :L]).abs().max().item()
        batch["per_item"].append(d)
        batch["max_abs"] = max(batch["max_abs"], d)
        batch["finite"] &= bool(torch.isfinite(b[j, :L]).all())
        batch["argmax_same"] &= bool(torch.equal(a[j, :L].argmax(-1), b[j, :L].argmax(-1)))
    opt = torch.optim.AdamW(dst.parameters(), lr=1e-4)
    opt_ids = {id(p) for g in opt.param_groups for p in g["params"]}
    all_ids = {id(p) for p in dst.parameters()}
    slices = W.new_slices(dst)
    out.update({"singles": singles, "batch": batch,
                "optimizer_has_all_params": opt_ids == all_ids,
                "new_slice_shapes": {k: [tuple(t.shape) for t in vs] for k, vs in slices.items()},
                "all_ok": (all(r["max_abs"] < 1e-4 and r["finite"] and r["argmax_same"] for r in singles)
                           and batch["max_abs"] < 1e-4 and batch["finite"] and batch["argmax_same"]
                           and opt_ids == all_ids)})
    (HERE / "VALIDATE_024.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print(json.dumps({"src_params": out["src_params"], "dst_params": out["dst_params"],
                      "single_max": max(r["max_abs"] for r in singles),
                      "batch_max": batch["max_abs"], "all_ok": out["all_ok"],
                      "optimizer_has_all_params": out["optimizer_has_all_params"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
