"""024 ZCode-A · eval23 wrapper with strict cfg-based c250k loading + public100."""
import csv
import hashlib
import subprocess
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(D / "023" / "ZCode-A"))
sys.path.insert(0, str(HERE))
import eval23 as E  # noqa: E402
E.HERE = HERE  # outputs stay under 024/ZCode-A

sys.path.insert(0, str(D / "013" / "ZCode-A" / "trainpkg_v3"))
import model2  # noqa: E402


def strict_load(path, device="cpu"):
    ck = torch.load(str(path), map_location=device, weights_only=True)
    cfg = ck.get("cfg") or {}
    for k in ("c1", "c2", "h"):
        if k not in cfg:
            raise SystemExit(f"checkpoint cfg missing {k}: {path}")
    if list(ck.get("strides", cfg.get("strides", []))) != [2, 1]:
        raise SystemExit(f"unexpected strides for {path}")
    m = model2.CTCNet(int(cfg["c1"]), int(cfg["c2"]), int(cfg["h"]))
    missing, unexpected = m.load_state_dict(ck["model"], strict=True)
    if missing or unexpected:
        raise SystemExit(f"state_dict mismatch {missing} {unexpected}")
    ref_cfg = m.config()
    for k in ("c1", "c2", "h", "params"):
        if ref_cfg[k] != cfg[k]:
            raise SystemExit(f"cfg mismatch {k}: {ref_cfg[k]} != {cfg[k]}")
    if int(ck.get("params", ref_cfg["params"])) != ref_cfg["params"]:
        raise SystemExit("stored params mismatch")
    return m.eval().to(device), ck


E.core.P7.load_ctc = strict_load
_orig_reg = E.sets_regression


def _public100():
    rows = list(csv.DictReader((D / "021" / "Harness-C" / "PUBLIC_DEV_100.csv")
                               .open(encoding="utf-8-sig")))
    out = []
    for x in rows:
        p = Path(x["file"])
        raw = p.read_bytes()
        if hashlib.sha256(raw).hexdigest() != x["sha256"]:
            raise SystemExit(f"public100 sha mismatch {x['id']}")
        buf = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(p), "-ar", "16000",
                                       "-ac", "1", "-f", "s16le", "-"])
        pcm = np.frombuffer(buf, dtype="<i2").copy()
        out.append({"id": x["id"], "speaker": "PUBLIC", "set": "public100", "pcm": pcm,
                    "pcm_sha256": hashlib.sha256(pcm.tobytes()).hexdigest(),
                    "ref_v": None, "intent": None, "answer": None, "text": x.get("ref"),
                    "qc_decision": None, "qc_reasons": None})
    if len(out) != 100:
        raise SystemExit(f"public100 rows {len(out)}")
    return out


def _sets_regression():
    return _orig_reg() + _public100()


E.sets_regression = _sets_regression

if __name__ == "__main__":
    E.main()
