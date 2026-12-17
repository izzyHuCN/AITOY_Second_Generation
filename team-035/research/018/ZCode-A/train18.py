"""018 ZCode-A · two-arm training entry.

Same 21-slot plan per step for both arms:
    9 old real | 6 common synthetic | 2 paired | 4 new takes
Control paired slot : same-V synthetic row (local_train)
Experiment paired   : same-V colleague recording (S01-S03), only after Harness-A PASS

The experiment arm refuses to run without a PASS whitelist; it never trains on an
unreviewed colleague recording. Personal audio stays local (data/real_wav), never
packaged or uploaded.

Per-step log: ordered samples + hashes, per-source gradients, frames, weight sha.
"""
import argparse
import csv
import hashlib
import io
import json
import random
import sys
import time
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import loader5  # noqa: E402
import ctcscore  # noqa: E402
import model2 as M  # noqa: E402

ACC14 = D / "014_总控验收"
ACC13 = D / "013_总控验收"
SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
ZIP = {"S01": SRC / "33f6e39befa9-5-S01.zip", "OUTER": SRC / "录音.zip"}
OUTER_MEMBER = {"S02": "录音/02/33f6e39befa9-5-S02.zip", "S03": "录音/03/33f6e39befa9-5-S03.zip"}


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pcm_sha_bytes(b):
    with wave.open(io.BytesIO(b)) as w:
        return hashlib.sha256(w.readframes(w.getnframes())).hexdigest()


def pcm_sha_file(p):
    with wave.open(str(p), "rb") as w:
        return hashlib.sha256(w.readframes(w.getnframes())).hexdigest()


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def weight_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode()); h.update(sd[k].detach().cpu().numpy().tobytes())
    return h.hexdigest()


def conv_len(n, s1=2, s2=1):
    n = (n + s1 - 1) // s1 if s1 > 1 else n
    return (n + s2 - 1) // s2 if s2 > 1 else n


def source_loss(model, rows, ld, device):
    feats = []
    for r in rows:
        f = ld.feat(r, r["id"])
        lab = ctcscore.encode(r["text"])
        if not lab:
            continue
        T = int(f.shape[0])
        if conv_len(T) < len(lab) + ctcscore.label_repeats(lab):
            continue
        feats.append((f, lab, T))
    if not feats:
        return None, 0
    Tmax = max(k[2] for k in feats)
    x = torch.zeros(len(feats), 40, Tmax)
    for j, (f, _l, T) in enumerate(feats):
        x[j, :, :T] = f.transpose(0, 1)
    lens = [k[2] for k in feats]
    logits = model(x.to(device), lengths=lens)
    total, frames = 0.0, 0
    for j, (_f, lab, T) in enumerate(feats):
        L = conv_len(T)
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        total = total + F.ctc_loss(lp, torch.tensor([lab], device=device), torch.tensor([L]),
                                   torch.tensor([len(lab)]), blank=0, reduction="sum", zero_infinity=False)
        frames += L
    return total, frames


def gnorm(loss, params):
    if loss is None:
        return 0.0
    gs = torch.autograd.grad(loss, params, retain_graph=True, allow_unused=True)
    return float(torch.sqrt(sum((g.pow(2).sum() for g in gs if g is not None), torch.tensor(0.0))))


def local_pool():
    """Clean local_train rows keyed by id; exclusions already applied when the plan was built."""
    rows = jsonl(D / "016_总控验收" / "local_train.jsonl")
    out = {}
    for r in rows:
        rid = f"{r['V']}__{r['speaker'].replace('libritts_r-', '')}__{r['mode']}"
        if rid in out:
            raise SystemExit(f"duplicate local synth id {rid}")
        out[rid] = {"id": rid, "text": r["text"], "wav": r["audio_path"],
                    "file_sha256": r["sha256"], "hash_kind": "file"}
    return out


def load_pass(path):
    recs = jsonl(path)
    out = {}
    for r in recs:
        V = r.get("V") or r.get("id") or r.get("v_id")
        verdict = (r.get("verdict") or r.get("status") or r.get("decision") or "").upper()
        if not V or verdict != "PASS":
            continue
        out[V] = r
    if not out:
        raise SystemExit(f"pass file has no PASS rows: {path}")
    return out


def extract_real(plan, pass_rows, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    cfgs = {}
    outer = zipfile.ZipFile(ZIP["OUTER"])
    zf = {"S01": zipfile.ZipFile(ZIP["S01"])}
    for sp in ("S02", "S03"):
        zf[sp] = zipfile.ZipFile(io.BytesIO(outer.read(OUTER_MEMBER[sp])))
    written = {}
    for st in plan:
        for r in st["pair_rows"]:
            V = r["V"]
            if V not in pass_rows:
                raise SystemExit(f"experiment refused: {V} has no Harness-A PASS")
            p = pass_rows[V]
            if p.get("pcm_sha256") and p["pcm_sha256"] != r["pcm_sha256"]:
                raise SystemExit(f"experiment refused: {V} PASS pcm differs from plan")
            sp, fn = r["member"].split(":", 1)
            raw = zf[sp].read(fn)
            if sha_bytes(raw) != r["file_sha256"] or pcm_sha_bytes(raw) != r["pcm_sha256"]:
                raise SystemExit(f"experiment refused: {V} zip member hash mismatch")
            dst = out_dir / f"{V}_{sp}.wav"
            dst.write_bytes(raw)
            if sha_file(dst) != r["file_sha256"]:
                raise SystemExit(f"extract write mismatch {V}")
            written[V] = {"path": str(dst), "file_sha256": r["file_sha256"],
                          "pcm_sha256": r["pcm_sha256"], "speaker": sp, "member": fn}
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--arm", required=True, choices=("control", "exp"))
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--init", default=str(D / "zcode-training-010" / "runs" / "ctc9_X1.pt"))
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--pass-file", default=None)
    ap.add_argument("--real-dir", default=str(HERE / "data" / "real_wav"))
    ap.add_argument("--out", default=str(HERE / "runs"))
    args = ap.parse_args()

    logf = HERE / "logs" / f"{args.run_id}.jsonl"
    if logf.exists():
        raise SystemExit(f"run_id already used: {args.run_id}")
    torch.set_num_threads(max(1, args.threads))
    random.seed(args.seed); np.random.seed(args.seed % (2 ** 32)); torch.manual_seed(args.seed)

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = loader5.CleanLoader(pipe, args.cache_dir)
    old, new = ld.target_old(), ld.new200()
    local = local_pool()
    plan = jsonl(args.plan)
    assert len(plan) >= args.steps
    for st in plan[:args.steps]:
        assert len(st["old9"]) + len(st["synth6"]) + len(st["pair2"]) + len(st["new4"]) == 21

    d40 = ACC14 / "留出40对照.csv"
    if not d40.exists():
        d40 = ACC13 / "留出40对照.csv"
    diag40 = {r["题号"] for r in csvrows(d40)}
    train160 = set(new) - diag40
    assert set(v for st in plan for v in st["new4"]) <= train160
    missing_syn = [sid for st in plan[:args.steps] for sid in st["synth6"] if sid not in local]
    if missing_syn:
        raise SystemExit(f"synth ids missing from local pool: {missing_syn[:5]}")

    real = {}
    if args.arm == "exp":
        if not args.pass_file:
            raise SystemExit("experiment arm requires --pass-file (Harness-A PASS)")
        real = extract_real(plan[:args.steps], load_pass(args.pass_file), Path(args.real_dir))
        if len(real) != len({r["V"] for st in plan[:args.steps] for r in st["pair_rows"]}):
            raise SystemExit("real extraction incomplete")

    device = torch.device(args.device)
    # every position must be trainable under P7; otherwise a slot would be silently
    # dropped and the 21-position equality between arms would break.
    bad = []
    for st in plan[:args.steps]:
        rs = ([old[v] for v in st["old9"]] + [local[sid] for sid in st["synth6"]]
              + [new[v] for v in st["new4"]])
        for r in st["pair_rows"]:
            if args.arm == "control":
                rs.append({"id": r["id"], "text": r["text"], "wav": r["wav"],
                           "file_sha256": r["file_sha256"], "hash_kind": "file"})
            else:
                x = real[r["V"]]
                rs.append({"id": r["V"], "text": r["text"], "wav": x["path"],
                           "file_sha256": x["file_sha256"], "hash_kind": "file"})
        for r in rs:
            f = ld.feat(r, r["id"])
            lab = ctcscore.encode(r["text"])
            T = int(f.shape[0])
            if not lab or conv_len(T) < len(lab) + ctcscore.label_repeats(lab):
                bad.append({"step": st["step"], "id": r["id"], "T": T, "chars": len(lab)})
    if bad:
        raise SystemExit(f"plan has {len(bad)} untrainable positions: {bad[:5]}")
    net = M.build("x1_109k")
    init_sha = sha_file(args.init)
    M.load_init(net, args.init, device)
    net.to(device)
    params = list(net.parameters())
    opt = torch.optim.AdamW(params, lr=args.lr)

    losses, frames_tot = [], 0
    gsrc = defaultdict(list)
    t0 = time.time()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    with logf.open("x", encoding="utf-8") as log:
        log.write(json.dumps({"event": "start", "run_id": args.run_id, "arm": args.arm,
                              "seed": args.seed, "plan": str(args.plan),
                              "plan_sha256": sha_file(args.plan), "init_sha256": init_sha,
                              "pipeline_hash": pipe["param_hash"], "positions": 21,
                              "pass_file": args.pass_file,
                              "watch": "no blind test; S04 dev only; OOS-50 dev only"},
                             ensure_ascii=False) + "\n")
        for step in range(1, min(args.steps, len(plan)) + 1):
            s = plan[step - 1]
            groups = {
                "old": [old[v] for v in s["old9"]],
                "synth": [local[sid] for sid in s["synth6"]],
                "pair": [],
                "new": [new[v] for v in s["new4"]],
            }
            for r in s["pair_rows"]:
                if args.arm == "control":
                    groups["pair"].append({"id": r["id"], "text": r["text"], "wav": r["wav"],
                                           "file_sha256": r["file_sha256"], "hash_kind": "file",
                                           "pcm": r["pcm_sha256"]})
                else:
                    x = real[r["V"]]
                    groups["pair"].append({"id": r["V"], "text": r["text"], "wav": x["path"],
                                           "file_sha256": x["file_sha256"], "hash_kind": "file",
                                           "pcm": x["pcm_sha256"]})
            src_loss, frames = {}, {}
            for kind, rs in groups.items():
                l, fr = source_loss(net, rs, ld, device)
                if l is None:
                    raise SystemExit(f"step {step}: {kind} not trainable")
                src_loss[kind], frames[kind] = l, fr
            gn = {k: gnorm(v, params) for k, v in src_loss.items()}
            total = sum(src_loss.values())
            opt.zero_grad(set_to_none=True); total.backward()
            gclip = torch.nn.utils.clip_grad_norm_(params, 5.0); opt.step()
            losses.append(float(total.detach())); frames_tot += sum(frames.values())
            for k in gn:
                gsrc[k].append(gn[k])
            log.write(json.dumps({"event": "step", "step": step, "loss": round(losses[-1], 4),
                                  "grad_clip": round(float(gclip), 2),
                                  "grad_by_source": {k: round(v, 2) for k, v in gn.items()},
                                  "frames_by_source": frames,
                                  "pair_source": ("synth" if args.arm == "control" else "real"),
                                  "ordered_samples": [{"kind": k, "id": r["id"],
                                                       "pcm_sha256": ld.verify(r),
                                                       "path": r["wav"] if k != "pair" or args.arm == "control"
                                                               else r["wav"]}
                                                      for k in groups for r in groups[k]],
                                  "weight_sha256": weight_sha(net)}, ensure_ascii=False) + "\n")
            log.flush()
            if step in (50, 100, 200) or step == min(args.steps, len(plan)):
                ck = Path(args.out) / f"{args.run_id}_s{step}.pt"
                torch.save({"model": net.state_dict(), "cfg": net.config(),
                            "strides": net.config()["strides"], "vocab": ctcscore.VOCAB,
                            "params": net.config()["params"], "steps": step, "run_id": args.run_id,
                            "arm": args.arm, "seed": args.seed, "init": args.init,
                            "init_sha256": init_sha, "plan": str(args.plan),
                            "plan_sha256": sha_file(args.plan),
                            "pipeline_hash": pipe["param_hash"],
                            "loader_version": loader5.LOADER_VERSION,
                            "weight_sha256": weight_sha(net)}, ck)
                print(json.dumps({"ckpt": str(ck), "step": step}), flush=True)
    summary = {"run_id": args.run_id, "arm": args.arm, "seed": args.seed,
               "steps": min(args.steps, len(plan)), "plan_sha256": sha_file(args.plan),
               "init_sha256": init_sha, "frames_total": frames_tot,
               "loss_first": round(losses[0], 4), "loss_last": round(losses[-1], 4),
               "grad_first": {k: round(v[0], 2) for k, v in gsrc.items()},
               "grad_last": {k: round(v[-1], 2) for k, v in gsrc.items()},
               "grad_mean": {k: round(float(np.mean(v)), 2) for k, v in gsrc.items()},
               "wall_s": round(time.time() - t0, 1), "weight_sha256_final": weight_sha(net),
               "pair_visits": sum(len(s["pair_rows"]) for s in plan[:args.steps]),
               "pair_source": ("synth" if args.arm == "control" else "real"),
               "log": str(logf)}
    (HERE / f"TRAIN18_{args.run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "arm", "frames_total", "loss_last",
                                              "pair_source")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
