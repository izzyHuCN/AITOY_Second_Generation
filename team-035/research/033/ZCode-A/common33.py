"""033 ZCode-A · common helpers: wide X1-h96 model, strict gate-level embedding,
length assertions, parameter/gradient grouping, peak working set."""
import ctypes
import ctypes.wintypes as wintypes
import hashlib
import json
import sys
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
for _p in (str(D / "022" / "ZCode-A"), str(D / "031" / "ZCode-A"),
           str(D / "032" / "ZCode-A"), str(D / "027" / "ZCode-A"),
           str(D.parents[1] / "handoff" / "zcode-ctc")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import train22 as T22  # noqa: E402
import train31 as T31  # noqa: E402
import train32 as T32  # noqa: E402

X1 = T22.X1
X1_SHA = T22.X1_SHA
PIPE_HASH = "06ba6c1b4ce7c054"
WIDE_C1, WIDE_C2, WIDE_H = 64, 96, 96
WIDE_ARCH = "x1_h96_wide"


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def weight_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode())
        h.update(sd[k].detach().cpu().numpy().tobytes())
    return h.hexdigest()


def build_narrow():
    return T22.M.build("x1_109k")


def build_wide():
    return T22.M.CTCNet(WIDE_C1, WIDE_C2, WIDE_H)


def embed_x1_into_wide(x1_path=None, seed=1401, std=0.05):
    """Strict gate-level embedding of narrow X1 (H=64) into wide (H=96).

    - conv1/conv2 copied exactly.
    - GRU each direction: old gate rows [r,z,n] for old 64 hidden units copied
      exactly into the first 64 units of each 96-unit gate block; old hidden-to-hidden
      block copied into columns 0:64 of old rows; columns 64:96 of old rows are zero
      (old hidden units do not depend on new hidden units); new 32-unit gate rows and
      new-to-new hidden weights initialized deterministically small nonzero.
    - fc: old input columns copied into forward 0:64 and backward 96:160 blocks;
      new 64 columns (32 forward + 32 backward) are exactly zero at init so initial
      logits equal X1; they are trainable and receive gradient at step 1 because new
      hidden states are nonzero; new GRU connections receive gradient from step 2.
    """
    x1_path = Path(x1_path or X1)
    if sha_file(x1_path) != X1_SHA:
        raise SystemExit("X1 sha mismatch")
    xck = torch.load(str(x1_path), map_location="cpu", weights_only=True)
    src = xck["model"]
    net = build_wide()
    g = torch.Generator().manual_seed(seed)
    st = {k: torch.zeros_like(v) for k, v in net.state_dict().items()}
    for k in ("conv1.weight", "conv1.bias", "conv2.weight", "conv2.bias", "fc.bias"):
        st[k] = src[k].clone()
    for suf in ("", "_reverse"):
        old_ih = src[f"gru.weight_ih_l0{suf}"]
        old_hh = src[f"gru.weight_hh_l0{suf}"]
        old_bih = src[f"gru.bias_ih_l0{suf}"]
        old_bhh = src[f"gru.bias_hh_l0{suf}"]
        nih = st[f"gru.weight_ih_l0{suf}"]
        nhh = st[f"gru.weight_hh_l0{suf}"]
        nbih = st[f"gru.bias_ih_l0{suf}"]
        nbhh = st[f"gru.bias_hh_l0{suf}"]
        for gate in range(3):
            o = gate * 64
            n = gate * 96
            nih[n:n + 64] = old_ih[o:o + 64]
            nih[n + 64:n + 96] = torch.randn(32, 96, generator=g) * std
            nhh[n:n + 64, :64] = old_hh[o:o + 64]
            nhh[n + 64:n + 96, :] = torch.randn(32, 96, generator=g) * std
            nbih[n:n + 64] = old_bih[o:o + 64]
            nbhh[n:n + 64] = old_bhh[o:o + 64]
    old_fc = src["fc.weight"]
    nfc = st["fc.weight"]
    nfc[:, 0:64] = old_fc[:, 0:64]
    nfc[:, 96:160] = old_fc[:, 64:128]
    # columns 64:96 and 160:192 remain exact zero
    net.load_state_dict(st, strict=True)
    net.eval()
    meta = {
        "x1_path": str(x1_path), "x1_sha256": X1_SHA,
        "embed_seed": seed, "new_init_std": std,
        "embedding": "gate-level old-64 into new-96; old rows cols64:96 zero; "
                     "new 32 gates + new-to-new hh small random; fc old columns exact, "
                     "new columns zero at init (learnable via nonzero new hidden); conv exact",
        "fc_new_columns_zero_at_init": True,
        "new_hidden_nonzero_by_construction": True,
        "wide_cfg": net.config(),
        "wide_init_weight_sha256": weight_sha(net),
        "param_groups": param_group_counts(net),
    }
    return net, meta


def param_group_counts(net):
    """Static parameter counts split old_core vs new_connect."""
    old_core = 0
    new_connect = 0
    for name, p in net.named_parameters():
        n = p.numel()
        if name.startswith("conv") or name == "fc.bias":
            old_core += n
        elif name.startswith("fc.weight"):
            # 29 x 192: old columns 0:64 & 96:160; new 64:96 & 160:192
            old_per_row = 64 + 64
            old_core += p.shape[0] * old_per_row
            new_connect += p.shape[0] * (p.shape[1] - old_per_row)
        elif name.startswith("gru.weight_ih"):
            # old rows 64 per 96 gate block for 3 gates x input 96
            old_rows = 3 * 64
            old_core += old_rows * p.shape[1]
            new_connect += (p.shape[0] - old_rows) * p.shape[1]
        elif name.startswith("gru.weight_hh"):
            # old core = old rows 64 per gate x old cols 64; rest new
            old_core += 3 * 64 * 64
            new_connect += n - 3 * 64 * 64
        elif name.startswith("gru.bias"):
            old_rows = 3 * 64
            old_core += old_rows
            new_connect += p.numel() - old_rows
        else:
            raise KeyError(name)
    return {"old_core_params": old_core, "new_connect_params": new_connect,
            "total_params": old_core + new_connect}


def grad_norm_groups(net):
    """L2 grad norm split old_core vs new_connect (uses current .grad)."""
    sq = {"old_core": 0.0, "new_connect": 0.0}
    for name, p in net.named_parameters():
        if p.grad is None:
            continue
        g = p.grad
        if name.startswith("conv") or name == "fc.bias":
            sq["old_core"] += float(g.pow(2).sum())
        elif name.startswith("fc.weight"):
            old = torch.cat([g[:, 0:64], g[:, 96:160]], dim=1)
            new = torch.cat([g[:, 64:96], g[:, 160:192]], dim=1)
            sq["old_core"] += float(old.pow(2).sum())
            sq["new_connect"] += float(new.pow(2).sum())
        elif name.startswith("gru.weight_ih"):
            old_rows = []
            new_rows = []
            for gate in range(3):
                o = gate * 96
                old_rows.append(g[o:o + 64])
                new_rows.append(g[o + 64:o + 96])
            sq["old_core"] += float(torch.cat(old_rows, 0).pow(2).sum())
            sq["new_connect"] += float(torch.cat(new_rows, 0).pow(2).sum())
        elif name.startswith("gru.weight_hh"):
            old_r = []
            new_r = []
            for gate in range(3):
                o = gate * 96
                old_r.append(g[o:o + 64, :64])
                new_r.append(g[o:o + 64, 64:])
                new_r.append(g[o + 64:o + 96, :])
            sq["old_core"] += float(torch.cat([x.reshape(-1) for x in old_r]).pow(2).sum())
            sq["new_connect"] += float(torch.cat([x.reshape(-1) for x in new_r]).pow(2).sum())
        elif name.startswith("gru.bias"):
            old_rows = []
            new_rows = []
            for gate in range(3):
                o = gate * 96
                old_rows.append(g[o:o + 64])
                new_rows.append(g[o + 64:o + 96])
            sq["old_core"] += float(torch.cat(old_rows).pow(2).sum())
            sq["new_connect"] += float(torch.cat(new_rows).pow(2).sum())
        else:
            raise KeyError(name)
    return {"old_core_l2": sq["old_core"] ** 0.5,
            "new_connect_l2": sq["new_connect"] ** 0.5}


class _PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def peak_working_set_mb():
    p = _PMC()
    p.cb = ctypes.sizeof(p)
    h = ctypes.windll.kernel32.GetCurrentProcess()
    fn = ctypes.windll.psapi.GetProcessMemoryInfo
    fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PMC), wintypes.DWORD]
    fn.restype = wintypes.BOOL
    if not fn(h, ctypes.byref(p), p.cb):
        return None
    return round(p.PeakWorkingSetSize / 1048576.0, 3)


def forward_logp(model, feat):
    with torch.no_grad():
        return model(feat.transpose(0, 1).unsqueeze(0))[0].log_softmax(-1)


def assert_logit_lengths(model, feat, logp, three_way):
    """Three-way length assertion: input frames -> logits frames -> conv_len length.
    Updates a dict counter; raises on mismatch."""
    Tin = int(feat.shape[0])
    Tlog = int(logp.shape[0])
    L1 = model.conv_len(Tin)
    L2 = T22.conv_len(Tin)
    three_way["checked"] += 1
    if not (Tlog == L1 == L2):
        three_way["mismatches"] += 1
        raise SystemExit(f"length assertion failed Tin={Tin} Tlog={Tlog} model={L1} ref={L2}")
    return Tlog


def letter_stats(logits_np_or_tensor, valid_lens=None):
    """Greedy argmax nonblank/space/letter stats over valid frames.
    logits: [B,T,V] or [T,V]; valid_lens optional list per row.
    """
    if isinstance(logits_np_or_tensor, torch.Tensor):
        a = logits_np_or_tensor.detach().cpu().argmax(-1)
    else:
        a = torch.as_tensor(logits_np_or_tensor).argmax(-1)
    if a.dim() == 1:
        a = a.unsqueeze(0)
        if valid_lens is None:
            valid_lens = [a.shape[1]]
    total_frames = 0
    nonblank = 0
    letters = 0
    space = 0
    utt_with = 0
    utt_with_letter = 0
    # ctcscore.VOCAB: 0=blank, 1=space, 2..28='a'..'z'
    for i in range(a.shape[0]):
        L = int(valid_lens[i]) if valid_lens is not None else a.shape[1]
        seq = a[i, :L]
        nb = int((seq != 0).sum())
        sp = int((seq == 1).sum())
        lt = int((seq >= 2).sum())
        total_frames += L
        nonblank += nb
        space += sp
        letters += lt
        if nb > 0:
            utt_with += 1
        if lt > 0:
            utt_with_letter += 1
    return {"frames": total_frames, "nonblank_frames": nonblank,
            "nonblank_frame_rate": round(nonblank / total_frames, 6) if total_frames else 0.0,
            "blank_frame_rate": round(1 - nonblank / total_frames, 6) if total_frames else 0.0,
            "letter_frames": letters,
            "letter_frame_rate": round(letters / total_frames, 6) if total_frames else 0.0,
            "space_frames": space,
            "space_frame_rate": round(space / total_frames, 6) if total_frames else 0.0,
            "utts": a.shape[0], "utts_with_nonblank": utt_with,
            "utt_with_nonblank_rate": round(utt_with / a.shape[0], 6) if a.shape[0] else 0.0,
            "utts_with_letter": utt_with_letter,
            "utt_with_letter_rate": round(utt_with_letter / a.shape[0], 6) if a.shape[0] else 0.0}
