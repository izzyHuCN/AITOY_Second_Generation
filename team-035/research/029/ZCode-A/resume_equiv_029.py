"""029 ZCode-A · local CPU 20+20 save/resume equivalence using non-private init.

Init: zcode-gpu-006/runs/ctc6_t2long_s30000.pt (synthetic-only training, 25,896
summary rows; no private user/S01-S05 audio). Pool: PORTABLE_PUBLIC_POOL_029.csv
(17,417 CC BY 4.0 train rows; public only). No cloud/GPU needed for equiv mode.
Fixed RNG stream (seeded random.Random, state saved/restored) and per-step batch
digest; continuous 40 steps must equal 20-save + restore + 20 on losses, batch
digests, RNG state digests, gradients and final weights.
"""
import argparse
import csv
import hashlib
import json
import random
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path[:0] = [str(D / "013" / "ZCode-A" / "trainpkg_v3"),
                str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")]
import model2  # noqa: E402
import pipeline7 as P7  # noqa: E402
import ctcscore  # noqa: E402

INIT = D / "zcode-gpu-006" / "runs" / "ctc6_t2long_s30000.pt"
INIT_SHA = "d91c5238afa10f9ef00d9707f8edb6654b5941890b1fee7bca129fd013c63704"
POOL = HERE / "PORTABLE_PUBLIC_POOL_029.csv"
PIPE = D / "zcode-training-010" / "PIPELINE.json"


def sha_file(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def state_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        t = sd[k].detach().cpu().contiguous()
        h.update(k.encode())
        h.update(str(tuple(t.shape)).encode())
        h.update(t.numpy().tobytes())
    return h.hexdigest()


def rng_digest(rng):
    st = rng.getstate()
    return hashlib.sha256(json.dumps([st[0], list(st[1]), st[2]]).encode()).hexdigest()


def load_pool(pool_path=POOL, root=D):
    pool_path = Path(pool_path)
    root = Path(root)
    with pool_path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 17417:
        raise SystemExit(f"pool rows {len(rows)}")
    rows.sort(key=lambda r: (r["sample_id"], r["file_sha256"]))
    for r in rows:
        p = root / r["audio_relpath"]
        if not p.exists():
            raise SystemExit(f"missing pool audio {r['audio_relpath']}")
    return rows


def conv_len(n, s1=2, s2=1):
    n = (n + s1 - 1) // s1 if s1 > 1 else n
    n = (n + s2 - 1) // s2 if s2 > 1 else n
    return n


def draw_and_step(model, opt, rng, rows, pool_cfg, step, batch_size, device, feat_cache, root=D):
    idxs = rng.sample(range(len(rows)), batch_size)
    items = []
    for i in idxs:
        r = rows[i]
        if i not in feat_cache:
            pcm = P7.read_wav(str(Path(root) / r["audio_relpath"]))
            feat = P7.process(pcm, pool_cfg)["feat"]
            feat_cache[i] = torch.as_tensor(feat, dtype=torch.float32)
        feat = feat_cache[i]
        lab = ctcscore.encode(r["text"])
        if not lab:
            continue
        T = int(feat.shape[0])
        if conv_len(T) < len(lab) + ctcscore.label_repeats(lab):
            continue
        items.append({"row": r, "idx": i, "feat": feat, "lab": lab, "T": T})
    digest_payload = {
        "step": step,
        "sampled": [{"idx": i, "sample_id": rows[i]["sample_id"],
                     "file_sha256": rows[i]["file_sha256"], "text": rows[i]["text"]} for i in idxs],
        "used_idx": [it["idx"] for it in items],
    }
    bdig = hashlib.sha256(json.dumps(digest_payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    rd = rng_digest(rng)
    if not items:
        return {"step": step, "batch_digest": bdig, "rng_digest": rd, "loss": None,
                "used": 0, "skipped": batch_size, "grad_norm": None, "weight_sha256": state_sha(model)}
    Tmax = max(it["T"] for it in items)
    x = torch.zeros(len(items), 40, Tmax, dtype=torch.float32)
    lenses = []
    for j, it in enumerate(items):
        x[j, :, :it["T"]] = it["feat"].transpose(0, 1)
        lenses.append(it["T"])
    logits = model(x.to(device), lengths=lenses)
    total = 0.0
    frames = 0
    for j, it in enumerate(items):
        L = conv_len(it["T"])
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        total = total + F.ctc_loss(lp, torch.tensor([it["lab"]], device=device),
                                   torch.tensor([L], device=device),
                                   torch.tensor([len(it["lab"])], device=device),
                                   blank=0, reduction="sum", zero_infinity=False)
        frames += L
    opt.zero_grad(set_to_none=True)
    total.backward()
    gn = float(torch.nn.utils.clip_grad_norm_(list(model.parameters()), 5.0))
    opt.step()
    return {"step": step, "batch_digest": bdig, "rng_digest": rd,
            "loss": round(float(total.detach()), 6), "used": len(items),
            "skipped": batch_size - len(items), "valid_frames": frames,
            "grad_norm": round(gn, 6), "weight_sha256": state_sha(model),
            "sample_ids": [it["row"]["sample_id"] for it in items]}


def new_model(init_path=INIT, expected_sha=INIT_SHA):
    if sha_file(init_path) != expected_sha:
        raise SystemExit("init checkpoint sha mismatch")
    m = model2.build("x1_109k")
    ck = torch.load(str(init_path), map_location="cpu", weights_only=True)
    m.load_state_dict(ck["model"], strict=True)
    m.train()
    return m


def save_ckpt(path, model, opt, rng, step, meta):
    st = rng.getstate()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": model.state_dict(), "opt": opt.state_dict(),
                "rng_version": int(st[0]), "rng_internal": [int(x) for x in st[1]],
                "rng_gauss": st[2], "step": int(step), **meta}, path)
    return sha_file(path)


def load_ckpt(path, model, opt, rng, meta):
    ck = torch.load(str(path), map_location="cpu", weights_only=True)
    for k, v in meta.items():
        if ck.get(k) != v:
            raise SystemExit(f"checkpoint metadata mismatch {k}: {ck.get(k)} != {v}")
    model.load_state_dict(ck["model"], strict=True)
    opt.load_state_dict(ck["opt"])
    rng.setstate((ck["rng_version"], tuple(ck["rng_internal"]), ck["rng_gauss"]))
    return int(ck["step"])


def run_steps(model, opt, rng, rows, pool_cfg, start, end, batch, device, cache, log_path, seed_meta, root=D):
    recs = []
    with Path(log_path).open("w", encoding="utf-8") as f:
        for step in range(start + 1, end + 1):
            t0 = time.time()
            rec = draw_and_step(model, opt, rng, rows, pool_cfg, step, batch, device, cache, root=root)
            rec["wall_s"] = round(time.time() - t0, 4)
            recs.append(rec)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return recs


def equiv(args):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    pool_path = Path(args.pool) if args.pool else POOL
    pool_root = Path(args.pool_root) if args.pool_root else D
    rows = load_pool(pool_path, pool_root)
    pipe_cfg = json.loads(PIPE.read_text(encoding="utf-8"))
    pool_sha = sha_file(pool_path)
    device = torch.device("cpu")
    meta = {"pool_sha256": pool_sha, "init_sha256": INIT_SHA,
            "pipeline_hash": pipe_cfg["param_hash"], "seed": args.seed,
            "batch_size": args.batch, "total_steps": 40}
    runs = HERE / "runs"
    logs = HERE / "logs"
    runs.mkdir(exist_ok=True)
    logs.mkdir(exist_ok=True)
    t0 = time.time()
    # continuous 40
    m1 = new_model()
    opt1 = torch.optim.AdamW(list(m1.parameters()), lr=1e-4)
    rng1 = random.Random(args.seed)
    c1 = {}
    p1 = run_steps(m1, opt1, rng1, rows, pipe_cfg, 0, 40, args.batch, device, c1,
                   logs / "resume29_continuous.jsonl", meta, root=pool_root)
    cont_final = state_sha(m1)
    cont_ck = save_ckpt(runs / "resume29_continuous_s40.pt", m1, opt1, rng1, 40, meta)
    # split 20 + restore + 20
    m2 = new_model()
    opt2 = torch.optim.AdamW(list(m2.parameters()), lr=1e-4)
    rng2 = random.Random(args.seed)
    c2 = {}
    p2a = run_steps(m2, opt2, rng2, rows, pipe_cfg, 0, 20, args.batch, device, c2,
                    logs / "resume29_split_part1.jsonl", meta, root=pool_root)
    sha20 = state_sha(m2)
    ck20 = save_ckpt(runs / "resume29_split_s20.pt", m2, opt2, rng2, 20, meta)
    # fresh restore in fresh objects/feature cache
    m3 = new_model()
    opt3 = torch.optim.AdamW(list(m3.parameters()), lr=1e-4)
    rng3 = random.Random(1)
    step0 = load_ckpt(runs / "resume29_split_s20.pt", m3, opt3, rng3, meta)
    restored_sha20 = state_sha(m3)
    c3 = {}
    p2b = run_steps(m3, opt3, rng3, rows, pipe_cfg, step0, 40, args.batch, device, c3,
                    logs / "resume29_split_part2.jsonl", meta, root=pool_root)
    split_final = state_sha(m3)
    split_ck = save_ckpt(runs / "resume29_split_s40.pt", m3, opt3, rng3, 40, meta)
    # compare
    def strip(rs):
        return [{k: v for k, v in r.items() if k != "wall_s"} for r in rs]
    diffs = []
    for i in range(20):
        if strip([p1[i]]) != strip([p2a[i]]):
            diffs.append({"step": i + 1, "where": "part1"})
    for i in range(20):
        if strip([p1[20 + i]]) != strip([p2b[i]]):
            diffs.append({"step": 21 + i, "where": "part2"})
    # parameter max abs diff
    sd1 = m1.state_dict(); sd3 = m3.state_dict()
    maxdiff = max(float((sd1[k].float() - sd3[k].float()).abs().max()) for k in sd1)
    out = {
        "task": "029 ZCode-A", "kind": "resume_equiv",
        "init": {"path": str(INIT), "sha256": INIT_SHA,
                 "strict_load_x1_params": 109629,
                 "provenance": "zcode-gpu-006 ctc6_t2long_s30000.pt; synthetic-only rows=25,896; "
                               "no private user/S01-S05 audio"},
        "pool": {"path": str(POOL), "sha256": pool_sha, "rows": len(rows),
                 "license": "CC BY 4.0 portable public pool"},
        "pipeline": {"version": pipe_cfg["version"], "param_hash": pipe_cfg["param_hash"]},
        "design": {"mode": "continuous 40 steps vs split 20-save + restore + 20",
                   "seed": args.seed, "batch_size": args.batch,
                   "batch_digest": "sha256 of ordered sampled rows + used indices",
                   "rng": "random.Random(seed) state saved as version/internal/gauss in checkpoint"},
        "checkpoints": {"split_s20_sha256": ck20, "continuous_s40_sha256": cont_ck,
                        "split_s40_sha256": split_ck},
        "state": {"step20_sha_before": sha20, "step20_sha_restored": restored_sha20,
                  "continuous_final_sha256": cont_final, "split_final_sha256": split_final,
                  "final_weight_max_abs_diff": maxdiff},
        "step_differences": diffs,
        "all_equal": len(diffs) == 0 and maxdiff == 0.0 and cont_final == split_final and sha20 == restored_sha20,
        "first_step": p1[0], "step20": p1[19], "step21": p1[20], "step40": p1[39],
        "per_run_wall_s": {"equiv_total": round(time.time() - t0, 2)},
        "losses_finite": all(r["loss"] is not None for r in p1 + p2a + p2b),
    }
    (HERE / "RESUME_EQUIV_029.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("all_equal", "step_differences", "state")}, ensure_ascii=False))


def train_cli(args):
    torch.set_num_threads(1)
    if args.device.startswith("cpu"):
        torch.use_deterministic_algorithms(True)
    torch.manual_seed(args.seed)
    pool_path = Path(args.pool) if args.pool else POOL
    pool_root = Path(args.pool_root) if args.pool_root else D
    rows = load_pool(pool_path, pool_root)
    pipe_cfg = json.loads(PIPE.read_text(encoding="utf-8"))
    device = torch.device(args.device)
    init_path = Path(args.init) if args.init else INIT
    init_sha = args.init_sha or (INIT_SHA if init_path.resolve() == INIT.resolve() else None)
    if init_sha is None:
        raise SystemExit("pass --init-sha for non-default init")
    if sha_file(init_path) != init_sha:
        raise SystemExit("init sha mismatch")
    meta = {"pool_sha256": sha_file(pool_path), "init_sha256": init_sha,
            "pipeline_hash": pipe_cfg["param_hash"], "seed": args.seed,
            "batch_size": args.batch, "total_steps": args.steps}
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    model = new_model(init_path, init_sha)
    model.to(device)
    opt = torch.optim.AdamW(list(model.parameters()), lr=args.lr)
    rng = random.Random(args.seed)
    start = 0
    if args.resume:
        start = load_ckpt(args.resume, model, opt, rng, meta)
    cache = {}
    recs = run_steps(model, opt, rng, rows, pipe_cfg, start, start + args.steps, args.batch,
                     device, cache, outdir / "train_public.jsonl", meta, root=pool_root)
    end_step = start + args.steps
    ck = save_ckpt(outdir / f"public_x1_s{end_step}.pt", model, opt, rng, end_step, meta)
    print(json.dumps({"steps": args.steps, "end_step": end_step, "final_weight_sha256": state_sha(model),
                      "ckpt_sha256": ck, "loss_first": recs[0]["loss"], "loss_last": recs[-1]["loss"],
                      "device": args.device}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="equiv", choices=("equiv", "train"))
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--init", default=None)
    ap.add_argument("--init-sha", default=None)
    ap.add_argument("--pool", default=None)
    ap.add_argument("--pool-root", default=None)
    ap.add_argument("--resume", default=None)
    ap.add_argument("--out-dir", default=str(HERE / "runs"))
    args = ap.parse_args()
    if args.mode == "equiv":
        equiv(args)
    else:
        train_cli(args)


if __name__ == "__main__":
    main()
