"""030 ZCode-A · X1 fold training: arm A (022 F original), B (balanced synthetic
positive sampling), C (B + 61-intent auxiliary head, removed on export).

A reproduces 022 F fold recipe exactly: same X1 init, P7 pipeline, 400 steps,
lr 1e-4, stream order old9 + synth6 + pair2 + new4, pair loss frame weighting.
B keeps old9, pair2 (P/K fold table), new4 unchanged and replaces only the 6
synthetic clean-positive slots per step with hierarchical sampling:
uniform intent -> uniform wording/V within intent -> distinct speaker voice for
that V (speed modes are not separate voices) -> one available mode file.
C adds masked-mean-pooled BiGRU(128) -> Linear(128,61) intent head with
loss = CTC + 0.1 * CE; head is omitted from exported X1 checkpoint.
"""
import argparse
import copy
import csv
import hashlib
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(D / "022" / "ZCode-A"))
import train22 as T22  # noqa: E402

X1 = T22.X1
X1_SHA = T22.X1_SHA


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def weight_sha(model):
    h = hashlib.sha256()
    sd = model.state_dict()
    for k in sorted(sd):
        h.update(k.encode())
        h.update(sd[k].detach().cpu().numpy().tobytes())
    return h.hexdigest()


def jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


class IntentAuxHead(nn.Module):
    def __init__(self, dim=128, n=61):
        super().__init__()
        self.proj = nn.Linear(dim, n)

    def forward(self, gru_out, lengths):
        pooled = []
        for i, n in enumerate(lengths):
            n = max(1, int(n))
            pooled.append(gru_out[i, :n].mean(dim=0))
        return self.proj(torch.stack(pooled))


def forward_with_gru(model, x, lengths):
    """Exact mirror of model2.CTCNet.forward but returns padded GRU output too."""
    y = torch.relu(model.conv1(x))
    if lengths is not None:
        m = torch.ones(y.shape[0], 1, y.shape[2], device=y.device, dtype=y.dtype)
        for i, n in enumerate(lengths):
            l1 = (int(n) + model.s1 - 1) // model.s1 if model.s1 > 1 else int(n)
            if l1 < y.shape[2]:
                m[i, :, l1:] = 0
        y = y * m
    y = torch.relu(model.conv2(y))
    if lengths is not None:
        m = torch.ones(y.shape[0], 1, y.shape[2], device=y.device, dtype=y.dtype)
        for i, n in enumerate(lengths):
            l1 = (int(n) + model.s1 - 1) // model.s1 if model.s1 > 1 else int(n)
            l2 = (l1 + model.s2 - 1) // model.s2 if model.s2 > 1 else l1
            if l2 < y.shape[2]:
                m[i, :, l2:] = 0
        y = y * m
    y = y.transpose(1, 2)
    if lengths is None:
        gru_out, _ = model.gru(y)
        glens = [y.shape[1]] * y.shape[0]
    else:
        lens = [max(1, model.conv_len(int(n))) for n in lengths]
        packed = pack_padded_sequence(y, lens, batch_first=True, enforce_sorted=False)
        out, _ = model.gru(packed)
        gru_out, glens = pad_packed_sequence(out, batch_first=True)
        glens = [int(v) for v in glens]
    logits = model.fc(gru_out)
    return logits, gru_out, glens


def source_loss_aux(model, head, rows, ld, device, intent_idx, need_gru=False):
    feats = []
    for r in rows:
        f = T22.feat_of(r, ld)
        lab = T22.ctcscore.encode(r["text"])
        if not lab:
            continue
        T = int(f.shape[0])
        if T22.conv_len(T) < len(lab) + T22.ctcscore.label_repeats(lab):
            continue
        feats.append((r, f, lab, T))
    if not feats:
        return None, None, 0
    Tmax = max(k[3] for k in feats)
    x = torch.zeros(len(feats), 40, Tmax)
    for j, (_r, f, _l, T) in enumerate(feats):
        x[j, :, :T] = f.transpose(0, 1)
    lens = [k[3] for k in feats]
    logits, gru_out, glens = forward_with_gru(model, x.to(device), lens)
    total, frames = 0.0, 0
    for j, (_r, _f, lab, T) in enumerate(feats):
        L = T22.conv_len(T)
        lp = logits[j, :L].log_softmax(-1).unsqueeze(1)
        total = total + F.ctc_loss(lp, torch.tensor([lab], device=device), torch.tensor([L]),
                                   torch.tensor([len(lab)]), blank=0, reduction="sum",
                                   zero_infinity=False)
        frames += L
    if head is not None:
        tgt = torch.tensor([intent_idx[r["id"]] for r, _f, _l, _t in feats], dtype=torch.long,
                           device=device)
        ce = F.cross_entropy(head(gru_out, glens), tgt, reduction="sum")
    else:
        ce = None
    return total, ce, frames


def sample_b_streams(base_streams, local_rows, intent_of_v, seed, steps=400, slots_per_step=6):
    """Hierarchical intent -> wording(V) -> distinct speaker voice -> mode file."""
    by_v = defaultdict(list)
    for rid, r in local_rows.items():
        parts = rid.split("__")
        V, voice, mode = parts[0], parts[1], parts[2]
        by_v[V].append({"id": rid, "V": V, "voice": voice, "mode": mode, "row": r})
    intents = sorted({intent_of_v[v] for v in by_v})
    by_intent = defaultdict(list)
    for v in sorted(by_v):
        by_intent[intent_of_v[v]].append(v)
    voices_of = {v: sorted({x["voice"] for x in xs}) for v, xs in by_v.items()}
    modes_of = defaultdict(list)
    for v, xs in by_v.items():
        for x in xs:
            modes_of[(v, x["voice"])].append(x["row"])
    for k in modes_of:
        modes_of[k].sort(key=lambda r: r["id"])
    rng = random.Random(seed * 1000003 + 29)

    def cycle(items, state, key):
        if not state.get(key):
            order = list(items)
            rng.shuffle(order)
            state[key] = order
        return state[key].pop(0)

    intent_state = {}
    v_state = {}
    voice_state = {}
    mode_state = {}
    draws = []
    total = steps * slots_per_step
    for k in range(total):
        intent = cycle(intents, intent_state, "intent")
        V = cycle(by_intent[intent], v_state, intent)
        voice = cycle(voices_of[V], voice_state, V)
        row = cycle(modes_of[(V, voice)], mode_state, (V, voice))
        draws.append({"step": k // slots_per_step + 1, "slot": 9 + k % slots_per_step,
                      "intent": intent, "V": V, "voice": voice, "mode": row["id"].split("__")[2],
                      "id": row["id"], "text": row["text"], "file_sha256": row["file_sha256"],
                      "pcm_sha256": row["pcm"], "wav": row["wav"], "row": row})
    streams = copy.deepcopy(base_streams)
    for s in streams:
        step = s["step"]
        rows = [d for d in draws if d["step"] == step]
        assert len(rows) == slots_per_step
        for j, d in enumerate(rows):
            s["rows"][9 + j] = d["row"]
            s["synth"][j] = d["row"]
        s["synth_meta"] = [{k: v for k, v in d.items() if k != "row"} for d in rows]
    stats = {
        "draws": len(draws),
        "intent_counts": dict(sorted(Counter(d["intent"] for d in draws).items())),
        "voice_counts": dict(sorted(Counter(d["voice"] for d in draws).items())),
        "mode_counts": dict(sorted(Counter(d["mode"] for d in draws).items())),
        "unique_V": len({d["V"] for d in draws}),
        "rng_seed": seed * 1000003 + 29,
    }
    return streams, stats, draws


def validate_intents(old, new, local, vindex):
    intents = sorted({r["intent"] for r in vindex.values() if r.get("intent")})
    iid = {x: i for i, x in enumerate(intents)}
    intent_idx = {}
    for rid, r in old.items():
        intent_idx[rid] = iid[vindex[rid]["intent"]]
    for rid, r in new.items():
        intent_idx[rid] = iid[vindex[rid]["intent"]]
    for rid, r in local.items():
        V = rid.split("__")[0]
        intent_idx[rid] = iid[vindex[V]["intent"]]
    return intents, iid, intent_idx


def get_vindex():
    return {r["v_id"]: r for r in jl(D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}


def load_cache_loader(pipe, cache_dir=None):
    ld = T22.loader5.CleanLoader(pipe, cache_dir=cache_dir)
    ld.memos = {}
    return ld


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--speaker", required=True, choices=("S01", "S02", "S03", "S04"))
    ap.add_argument("--seed", type=int, required=True, choices=(1401, 1402))
    ap.add_argument("--arm", required=True, choices=("A", "B", "C"))
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--lambda-intent", type=float, default=0.1)
    ap.add_argument("--out", default=str(HERE / "runs"))
    ap.add_argument("--logdir", default=str(HERE / "logs"))
    ap.add_argument("--cache-dir", default=str(HERE / "featcache"))
    ap.add_argument("--resume", default=None)
    ap.add_argument("--check-repro-log", default=None,
                    help="021/022 frozen 022F jsonl to compare step-by-step weight/loss")
    ap.add_argument("--aux-grad-steps", default="1,2,20,200,400")
    args = ap.parse_args()
    run_id = args.run_id or f"{args.arm}_{args.speaker}_{args.seed}"
    logpath = Path(args.logdir) / f"{run_id}.jsonl"
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    Path(args.logdir).mkdir(parents=True, exist_ok=True)
    if logpath.exists() and not args.resume:
        raise SystemExit(f"log already exists: {logpath}")
    assert args.threads <= 2, "CPU limit is 2 threads"
    torch.set_num_threads(args.threads)
    random.seed(args.seed)
    np.random.seed(args.seed % (2 ** 32))
    torch.manual_seed(args.seed)
    if sha_file(X1) != X1_SHA:
        raise SystemExit("X1 init sha mismatch")
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    assert pipe["param_hash"] == "06ba6c1b4ce7c054"
    ld = load_cache_loader(pipe, args.cache_dir)
    old, new = ld.target_old(), ld.new200()
    local = T22.local_pool()
    base_streams = T22.build_fold(args.speaker, args.seed, args.steps, old, new, local)
    vindex = get_vindex()
    intents, iid, intent_idx = validate_intents(old, new, local, vindex)
    synth_stats = None
    draws = None
    if args.arm in ("B", "C"):
        streams, synth_stats, draws = sample_b_streams(base_streams, local, {v: vindex[v]["intent"] for v in vindex},
                                                       args.seed, args.steps)
    else:
        streams = base_streams
    # strict checks: all rows have ids/text; no held-out speaker PCM can be in streams
    heldout_pcm = set()
    for r in T22.csvrows(D / "018_录音预审" / "train_candidate.csv"):
        if r["speaker"] == args.speaker:
            heldout_pcm.add(r["pcm_sha256"])
    for r in T22.csvrows(D / "018_录音预审" / "dev.csv"):
        if r["speaker"] == args.speaker:
            heldout_pcm.add(r["pcm_sha256"])
    leak = 0
    for s in streams:
        for r in s["rows"]:
            if T22.ld_pcm(r) in heldout_pcm:
                leak += 1
    if leak:
        raise SystemExit(f"heldout PCM leak in training stream: {leak}")

    # model/optimizer/head
    device = torch.device("cpu")
    net = T22.M.build("x1_109k")
    if args.resume:
        ck = torch.load(args.resume, map_location="cpu", weights_only=True)
        net.load_state_dict(ck["model"], strict=True)
        head = None
        if args.arm == "C":
            head = IntentAuxHead(128, len(intents))
            head.load_state_dict(ck["intent_head"], strict=True)
        start_step = int(ck["step"])
        opt = torch.optim.AdamW(list(net.parameters()) + (list(head.parameters()) if head else []), lr=args.lr)
        opt.load_state_dict(ck["opt"])
        logmode = "a"
    else:
        xck = torch.load(str(X1), map_location="cpu", weights_only=True)
        net.load_state_dict(xck["model"], strict=True)
        head = IntentAuxHead(128, len(intents)) if args.arm == "C" else None
        params = list(net.parameters()) + (list(head.parameters()) if head else [])
        opt = torch.optim.AdamW(params, lr=args.lr)
        start_step = 0
        logmode = "w"
    net.train()
    if head is not None:
        head.train()
    aux_check_steps = {int(x) for x in args.aux_grad_steps.split(",") if x.strip()}
    repro_rows = None
    if args.check_repro_log:
        repro_rows = [r for r in jl(args.check_repro_log) if r.get("event") == "step"]
    losses, frames_tot = [], 0
    t0 = time.time()
    with logpath.open(logmode, encoding="utf-8") as log:
        if not args.resume:
            log.write(json.dumps({"event": "start", "run_id": run_id, "arm": args.arm,
                                  "fold": f"{args.speaker}_{args.seed}", "heldout": args.speaker,
                                  "seed": args.seed, "init": str(X1), "init_sha256": X1_SHA,
                                  "steps": args.steps, "lr": args.lr, "threads": args.threads,
                                  "pipeline_hash": pipe["param_hash"], "positions": 21,
                                  "parent_weights": {"init": str(X1), "sha256": X1_SHA,
                                                     "note": "all arms start from 010-X1; never from p400 or another fold"},
                                  "intent_count": len(intents),
                                  "lambda_intent": args.lambda_intent if args.arm == "C" else 0.0,
                                  "sampling": ("original 022F P/K plan" if args.arm == "A" else
                                               "B hierarchical intent->V->distinct voice->mode; old9/pair2/new4 unchanged"),
                                  "synth_stats": synth_stats,
                                  "heldout_pcm_leak": leak,
                                  "frontend_param_hash": pipe["param_hash"]},
                             ensure_ascii=False) + "\n")
        for s in streams:
            step = s["step"]
            if step <= start_step:
                continue
            kf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["krows"])
            mf = sum(T22.conv_len(int(T22.feat_of(r, ld).shape[0])) for r in s["pair"])
            wnum, wden = min(kf, mf), mf
            pw = wnum / wden
            if args.arm == "C":
                src_ctc, src_ce, frames = {}, {}, {}
                for kind, rs in (("old", s["old"]), ("synth", s["synth"]),
                                 ("pair", s["pair"]), ("new", s["new"])):
                    l, ce, fr = source_loss_aux(net, head, rs, ld, device, intent_idx, need_gru=True)
                    if l is None:
                        raise SystemExit(f"{run_id} step {step}: {kind} not trainable")
                    src_ctc[kind], src_ce[kind], frames[kind] = l, ce, fr
                if frames["pair"] != mf:
                    raise SystemExit("pair frames mismatch")
                ctc_total = (src_ctc["old"] + src_ctc["synth"] + src_ctc["pair"] * pw + src_ctc["new"])
                ce_total = sum(v for v in src_ce.values() if v is not None)
                total = ctc_total + args.lambda_intent * ce_total
                all_params = list(net.parameters()) + list(head.parameters())
                aux_info = {"ce_total": round(float(ce_total.detach()), 4),
                            "ce_by_source": {k: round(float(v.detach()), 4) for k, v in src_ce.items() if v is not None},
                            "ctc_total": round(float(ctc_total.detach()), 4),
                            "ce_scaled": round(float(args.lambda_intent * ce_total.detach()), 4)}
                if step in aux_check_steps:
                    g_ce = torch.autograd.grad(args.lambda_intent * ce_total, all_params,
                                               retain_graph=True, allow_unused=True)
                    g_ctc = torch.autograd.grad(ctc_total, all_params, retain_graph=True, allow_unused=True)
                    gv_ce = torch.cat([(g.reshape(-1) if g is not None else torch.zeros(p.numel()))
                                       for g, p in zip(g_ce, all_params)])
                    gv_ctc = torch.cat([(g.reshape(-1) if g is not None else torch.zeros(p.numel()))
                                        for g, p in zip(g_ctc, all_params)])
                    w_before = head.proj.weight.detach().clone()
                    aux_info = {
                        "ce_total": round(float(ce_total.detach()), 4),
                        "ce_by_source": {k: round(float(v.detach()), 4) for k, v in src_ce.items() if v is not None},
                        "ctc_total": round(float(ctc_total.detach()), 4),
                        "ce_scaled": round(float(args.lambda_intent * ce_total.detach()), 4),
                        "ce_grad_norm_all": round(float(gv_ce.norm()), 4),
                        "ctc_grad_norm_all": round(float(gv_ctc.norm()), 4),
                        "ce_ctc_grad_cosine": round(float(torch.dot(gv_ce, gv_ctc) /
                                                          (gv_ce.norm() * gv_ctc.norm() + 1e-12)), 6),
                        "head_weight_grad_norm_from_ce": round(float(torch.autograd.grad(
                            args.lambda_intent * ce_total, head.proj.weight, retain_graph=True)[0].norm()), 4),
                        "prepare_delta_head_weight": True,
                    }
                opt.zero_grad(set_to_none=True)
                total.backward()
                if step in aux_check_steps:
                    ghn = float(head.proj.weight.grad.norm())
                    delta = float((head.proj.weight.detach() - w_before).abs().max())  # before opt = 0
                    aux_info["head_weight_grad_norm_after_backward"] = round(ghn, 4)
                    aux_info["head_weight_updated_after_step"] = None
                pre = float(torch.nn.utils.clip_grad_norm_(all_params, 5.0))
                opt.step()
                post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in all_params if p.grad is not None),
                                            torch.tensor(0.0))))
                if step in aux_check_steps:
                    aux_info["head_weight_delta_after_step"] = round(float(
                        (head.proj.weight.detach() - w_before).abs().max()), 6)
                    aux_info["head_weight_grad_norm_post"] = round(float(head.proj.weight.grad.norm()), 4)
                    aux_info["head_bias_grad_norm_post"] = round(float(head.proj.bias.grad.norm()), 4)
                loss_val = float(total.detach())
            else:
                src_loss, frames = {}, {}
                for kind, rs in (("old", s["old"]), ("synth", s["synth"]),
                                 ("pair", s["pair"]), ("new", s["new"])):
                    l, fr = T22.source_loss(net, rs, ld, device)
                    if l is None:
                        raise SystemExit(f"{run_id} step {step}: {kind} not trainable")
                    src_loss[kind], frames[kind] = l, fr
                if frames["pair"] != mf:
                    raise SystemExit("pair frames mismatch")
                pair_scaled = src_loss["pair"] if pw == 1.0 else src_loss["pair"] * pw
                total = src_loss["old"] + src_loss["synth"] + pair_scaled + src_loss["new"]
                params = list(net.parameters())
                opt.zero_grad(set_to_none=True)
                total.backward()
                pre = float(torch.nn.utils.clip_grad_norm_(params, 5.0))
                post = float(torch.sqrt(sum((p.grad.pow(2).sum() for p in params if p.grad is not None),
                                            torch.tensor(0.0))))
                opt.step()
                loss_val = float(total.detach())
                aux_info = None
                ctc_total = total
                ce_total = None
            losses.append(loss_val)
            frames_tot += sum(frames.values())
            wsha = weight_sha(net)
            ordered = []
            for i, r in enumerate(s["rows"]):
                kind = "pair" if i in (15, 16) else ("old" if i < 9 else ("synth" if i < 15 else "new"))
                rec = {"kind": kind, "id": r["id"], "pcm_sha256": T22.ld_pcm(r), "path": r["wav"],
                       "text": r["text"], "intent": vindex[r["id"].split("__")[0]]["intent"]}
                if kind == "synth" and "synth_meta" in s:
                    rec["sampling_meta"] = s["synth_meta"][i - 9]
                ordered.append(rec)
            bdig = hashlib.sha256(json.dumps([[x["kind"], x["id"], x["pcm_sha256"]] for x in ordered],
                                             separators=(",", ":")).encode()).hexdigest()
            rec = {"event": "step", "arm": args.arm, "step": step,
                   "pair_weight": round(pw, 8), "pair_weight_num": wnum, "pair_weight_den": wden,
                   "frames_k_pair": kf, "frames_mixed_pair": mf,
                   "loss": round(loss_val, 4),
                   "ctc_loss": round(float(ctc_total.detach()), 4),
                   "clip_before": round(pre, 2), "clip_after": round(post, 2),
                   "frames_by_source": frames,
                   "ordered_samples": ordered,
                   "batch_digest": bdig,
                   "weight_sha256": wsha}
            if args.arm == "C":
                rec["intent_aux"] = aux_info
                rec["head_weight_sha256"] = weight_sha(head)
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
            if repro_rows is not None:
                fr = repro_rows[step - 1]
                if fr["weight_sha256"] != wsha or abs(fr["loss"] - rec["loss"]) > 1e-6:
                    raise SystemExit(f"repro mismatch step {step}: weight {wsha} vs {fr['weight_sha256']} "
                                     f"loss {rec['loss']} vs {fr['loss']}")
            if step in (20, 200, 400) or step == args.steps:
                meta = {"steps": step, "run_id": run_id, "arm": args.arm, "speaker": args.speaker,
                        "seed": args.seed, "init": str(X1), "init_sha256": X1_SHA,
                        "pipeline_hash": pipe["param_hash"], "parent_weights": {"init_sha256": X1_SHA},
                        "weight_sha256": wsha, "params": net.config()["params"]}
                exp = {"model": net.state_dict(), "cfg": net.config(), "strides": net.config()["strides"],
                       "vocab": T22.ctcscore.VOCAB, **meta}
                if args.arm == "C":
                    exp["intent_head_removed"] = True
                    exp["note"] = "export contains X1 parameters only; training aux head intentionally omitted"
                torch.save(exp, outdir / f"{run_id}_s{step}.pt")
                if args.arm == "C":
                    torch.save({"intent_head": head.state_dict(), "step": step},
                               outdir / f"{run_id}_s{step}_aux.pt")
                train_ck = {"model": net.state_dict(), "opt": opt.state_dict(), "step": step, **meta}
                if args.arm == "C":
                    train_ck["intent_head"] = head.state_dict()
                torch.save(train_ck, outdir / f"{run_id}_train_s{step}.pt")
                print(json.dumps({"ckpt": str(outdir / f"{run_id}_s{step}.pt"), "step": step,
                                  "weight_sha256": wsha}), flush=True)
    summary = {"run_id": run_id, "arm": args.arm, "speaker": args.speaker, "seed": args.seed,
               "steps": args.steps, "init_sha256": X1_SHA, "pipeline_hash": pipe["param_hash"],
               "threads": args.threads, "frames_total": frames_tot,
               "loss_first": round(losses[0], 4) if losses else None,
               "loss_last": round(losses[-1], 4) if losses else None,
               "weight_sha256_final": weight_sha(net), "wall_s": round(time.time() - t0, 2),
               "log": str(logpath), "sampling": synth_stats,
               "check_repro": bool(args.check_repro_log),
               "lambda_intent": args.lambda_intent if args.arm == "C" else 0.0}
    if args.arm == "C":
        summary["intent_head_params"] = sum(p.numel() for p in head.parameters())
        summary["intent_head_weights"] = {k: float(v.detach().abs().sum()) for k, v in head.state_dict().items()}
    (HERE / f"TRAIN30_{run_id}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("run_id", "steps", "frames_total", "loss_last",
                                              "wall_s", "weight_sha256_final") if k in summary},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
