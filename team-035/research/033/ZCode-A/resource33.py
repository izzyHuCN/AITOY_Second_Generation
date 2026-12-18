"""033 ZCode-A · parameter / MAC / runtime memory accounting for X1 narrow vs H96 wide.

Parent computes theoretical params/MACs and spawns fresh subprocesses to measure
peak working set for baseline, narrow inference, wide inference and single forward
timing on a real feature (PC research only, not board latency).
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def layer_macs(c1, c2, h, T, vocab=29):
    L1 = (T + 1) // 2  # stride 2
    L2 = L1            # stride 1
    conv1 = L1 * c1 * 40 * 5
    conv2 = L2 * c2 * c1 * 5
    gru = L2 * 2 * 3 * (c2 * h + h * h)
    fc = L2 * (2 * h) * vocab
    return {"input_T": T, "logit_frames_L": L2, "conv1_macs": conv1, "conv2_macs": conv2,
            "gru_macs": gru, "fc_macs": fc, "total_macs": conv1 + conv2 + gru + fc,
            "macs_per_logit_frame": round((conv1 + conv2 + gru + fc) / L2, 2)}


def child(args):
    import numpy as np
    import torch
    import common33 as C
    torch.set_num_threads(1)
    out = {"kind": args.child, "baseline_peak_mb": C.peak_working_set_mb()}
    if args.child == "baseline":
        print(json.dumps(out)); return
    evf = sorted((HERE / "evalcache").glob("*.npy"))
    feat = None
    for p in evf:
        a = np.load(p)
        if a.ndim == 2 and a.shape[1] == 40:
            feat = torch.tensor(a, dtype=torch.float32)
            break
    if feat is None:
        raise SystemExit("no evalcache feature")
    if args.child == "narrow":
        model = C.build_narrow()
        ckpt = HERE.parents[1] / "032" / "ZCode-A" / "runs" / "C_S02_1401_s400.pt"
    else:
        model = C.build_wide()
        ckpt = HERE / "runs" / "W_S02_1401_s400.pt"
    ck = torch.load(str(ckpt), map_location="cpu", weights_only=True)
    model.load_state_dict(ck["model"], strict=True)
    model.eval()
    out.update({"ckpt": str(ckpt), "feat_T": int(feat.shape[0]),
                "param_tensor_bytes": sum(p.numel() * p.element_size() for p in model.parameters()),
                "peak_after_load_mb": C.peak_working_set_mb()})
    x = feat.transpose(0, 1).unsqueeze(0)
    with torch.no_grad():
        y = model(x)
        torch.cuda.synchronize() if torch.cuda.is_available() else None
        out["logits_shape"] = list(y.shape)
        times = []
        for _ in range(10):
            t0 = time.perf_counter()
            y = model(x)
            times.append((time.perf_counter() - t0) * 1000.0)
    out["single_forward_ms_median"] = round(sorted(times)[len(times) // 2], 3)
    out["single_forward_ms_min"] = round(min(times), 3)
    out["peak_working_set_mb"] = C.peak_working_set_mb()
    print(json.dumps(out))


def parent():
    import common33 as C
    with torch_import():
        narrow = C.build_narrow()
        wide = C.build_wide()
    narrow_cfg = narrow.config(); wide_cfg = wide.config()
    groups = C.param_group_counts(C.build_wide())
    res = {
        "task": "033 ZCode-A", "kind": "resource33",
        "params": {"narrow_x1": narrow_cfg, "wide_h96": wide_cfg,
                   "wide_groups": groups,
                   "delta_params": wide_cfg["params"] - narrow_cfg["params"],
                   "wide_param_tensor_bytes": wide_cfg["params"] * 4,
                   "narrow_param_tensor_bytes": narrow_cfg["params"] * 4},
        "macs": {"narrow_T301": layer_macs(64, 96, 64, 301),
                 "wide_T301": layer_macs(64, 96, 96, 301),
                 "narrow_T101": layer_macs(64, 96, 64, 101),
                 "wide_T101": layer_macs(64, 96, 96, 101)},
    }
    a = res["macs"]["narrow_T301"]; b = res["macs"]["wide_T301"]
    res["macs"]["ratio_wide_over_narrow_T301"] = round(b["total_macs"] / a["total_macs"], 4)
    child_res = {}
    for kind in ("baseline", "narrow", "wide"):
        cmd = [sys.executable, "-I", str(Path(__file__).resolve()), "--child", kind]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE), timeout=300)
        if p.returncode != 0:
            raise SystemExit(f"child {kind} failed rc={p.returncode}: {p.stderr[-500:]}")
        lines = [l for l in p.stdout.splitlines() if l.strip().startswith("{")]
        child_res[kind] = json.loads(lines[-1])
    res["runtime_memory_and_forward"] = child_res
    (HERE / "RESOURCE33.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({"params": res["params"], "macs_T301": {"narrow": a["total_macs"], "wide": b["total_macs"],
                                                             "ratio": res["macs"]["ratio_wide_over_narrow_T301"]},
                      "child": child_res}, ensure_ascii=False))


class torch_import:
    def __enter__(self):
        import torch  # noqa: F401
        return None
    def __exit__(self, *a):
        return False


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--child", default=None, choices=("baseline", "narrow", "wide"))
    a = ap.parse_args()
    if a.child:
        child(a)
    else:
        parent()
