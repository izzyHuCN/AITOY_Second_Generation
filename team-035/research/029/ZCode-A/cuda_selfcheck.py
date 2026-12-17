"""029 ZCode-A · CUDA self-check (offline; run only on an authorized GPU host)."""
import argparse
import json
import subprocess
import time
from pathlib import Path

import torch


def nvidia_smi():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.free,temperature.gpu",
             "--format=csv,noheader"], timeout=15, text=True)
        return {"ok": True, "lines": [x.strip() for x in out.strip().splitlines() if x.strip()]}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    res = {"task": "029 ZCode-A", "torch": torch.__version__, "cuda_available": bool(torch.cuda.is_available()),
           "cuda_version": torch.version.cuda, "cuda_device_count": torch.cuda.device_count(),
           "nvidia_smi": nvidia_smi()}
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        res["device"] = {"name": p.name, "capability": [p.major, p.minor],
                         "total_memory_mb": round(p.total_memory / 1048576, 1)}
        torch.manual_seed(0)
        a = torch.randn(1024, 1024, device="cuda")
        b = torch.randn(1024, 1024, device="cuda")
        for _ in range(3):
            a @ b
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        n = 20
        for _ in range(n):
            c = a @ b
        torch.cuda.synchronize()
        dt = (time.perf_counter() - t0) / n
        res["matmul_1024_float32_ms"] = round(dt * 1000, 3)
        res["matmul_finite"] = bool(torch.isfinite(c).all())
        res["memory_allocated_mb"] = round(torch.cuda.memory_allocated() / 1048576, 1)
        res["memory_reserved_mb"] = round(torch.cuda.memory_reserved() / 1048576, 1)
    else:
        res["device"] = None
        res["note"] = "CPU-only host; CUDA checks not exercised here. Do not launch GPU job from this result."
    if args.out:
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
