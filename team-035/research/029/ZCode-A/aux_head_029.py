"""029 ZCode-A · low-cost auxiliary intent objective for X1 (61 intents).

Proposal: masked mean-pool over valid BiGRU output frames (2*h=128) -> Linear(128,61),
loss = CTC + lambda * CE (lambda=0.1, labels only where known; public rows have no
intent label and contribute CTC only). Character CTC stays the primary output;
the auxiliary head is never used to hard-route by ground-truth intent.
"""
import json
import sys
from pathlib import Path

import torch
import torch.nn as nn

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
sys.path.insert(0, str(D / "013" / "ZCode-A" / "trainpkg_v3"))
import model2  # noqa: E402


class IntentAuxHead(nn.Module):
    def __init__(self, dim=128, n_intents=61):
        super().__init__()
        self.proj = nn.Linear(dim, n_intents)

    def forward(self, gru_out, lengths):
        # gru_out: [B, T, 128] packed output; lengths: valid conv frames per item
        pooled = []
        for i, n in enumerate(lengths):
            n = max(1, int(n))
            pooled.append(gru_out[i, :n].mean(dim=0))
        return self.proj(torch.stack(pooled))


def x1_param_breakdown():
    c1, c2, h, vocab = 64, 96, 64, 29
    conv1 = 40 * c1 * 5 + c1
    conv2 = c1 * c2 * 5 + c2
    gru_dir = (3 * h * c2 + 3 * h * h) + (3 * h + 3 * h)
    gru = 2 * gru_dir
    fc = 2 * h * vocab + vocab
    return {"conv1": conv1, "conv2": conv2, "bigru_bidirectional": gru, "fc": fc,
            "total": conv1 + conv2 + gru + fc}


def x1_macs_per_out_frame():
    c1, c2, h, vocab = 64, 96, 64, 29
    conv1 = 40 * c1 * 5
    conv2 = c1 * c2 * 5
    gru = 2 * (3 * h * c2 + 3 * h * h)
    fc = 2 * h * vocab
    return {"conv1": conv1, "conv2": conv2, "bigru": gru, "fc": fc,
            "total_per_out_frame": conv1 + conv2 + gru + fc}


def main():
    torch.manual_seed(0)
    intents = [f"I{i:02d}" for i in range(61)]
    model = model2.build("x1_109k")
    head = IntentAuxHead(128, len(intents))
    params_head = sum(p.numel() for p in head.parameters())
    captured = {}
    def hook(_m, _inp, out):
        if isinstance(out, tuple):
            ps = out[0]
            if isinstance(ps, torch.nn.utils.rnn.PackedSequence):
                padded, plens = torch.nn.utils.rnn.pad_packed_sequence(ps, batch_first=True)
                captured["gru_out"] = padded
                captured["gru_lens"] = plens
            else:
                captured["gru_out"] = out[0]
        else:
            captured["gru_out"] = out
    handle = model.gru.register_forward_hook(hook)
    x = torch.randn(2, 40, 40)  # [B, 40, T=40 input frames]
    lengths = [30, 40]
    logits = model(x, lengths=lengths)
    handle.remove()
    gru_out = captured["gru_out"]
    valid = [int(n) for n in captured.get("gru_lens", [(int(n) + 1) // 2 for n in lengths])]
    ilogits = head(gru_out, valid)
    ctc_loss = logits.pow(2).mean()  # dummy differentiable loss for shape test
    ce = torch.nn.functional.cross_entropy(ilogits, torch.tensor([0, 5]))
    loss = ctc_loss + 0.1 * ce
    loss.backward()
    grads = {"head_weight_nonzero": float(head.proj.weight.grad.abs().sum()),
             "head_bias_nonzero": float(head.proj.bias.grad.abs().sum()),
             "gru_weight_grad_nonzero": float(model.gru.weight_ih_l0.grad.abs().sum()),
             "fc_weight_grad_nonzero": float(model.fc.weight.grad.abs().sum())}
    # demonstrate existing train2.py intent_aux shape bug (mean logits 29 -> Linear(128,61))
    old_head = nn.Linear(128, 61)
    try:
        _ = old_head(logits[0].mean(0))
        old_bug = "unexpectedly_no_error"
    except Exception as e:
        old_bug = f"{type(e).__name__}: {e}"

    pb = x1_param_breakdown()
    pf = x1_macs_per_out_frame()
    macs_head_linear = 128 * 61
    table = []
    for t_out, equiv_s in ((75, 1.5), (150, 3.0), (300, 6.0)):
        x1_macs = pf["total_per_out_frame"] * t_out
        pool_adds = 128 * max(0, t_out - 1)
        head_macs = macs_head_linear * 1  # utterance-level linear after pooling
        # count multiply-adds; pooled mean adds presented separately
        pct_linear = 100.0 * head_macs / x1_macs
        pct_with_pool = 100.0 * (head_macs + pool_adds) / (x1_macs + head_macs + pool_adds)
        table.append({"approx_seconds": equiv_s, "x1_output_frames": t_out,
                      "x1_macs": x1_macs, "head_linear_macs": head_macs,
                      "head_pool_adds": pool_adds,
                      "head_pct_of_x1_macs_linear_only": round(pct_linear, 4),
                      "head_pct_linear_plus_pool_ops": round(pct_with_pool, 4)})
    out = {
        "task": "029 ZCode-A", "kind": "aux_head_proposal",
        "model": "X1 (109,629 params; conv1 40->64 s2, conv2 64->96 s1, BiGRU 96->64, fc 128->29)",
        "x1_param_breakdown": pb,
        "x1_macs_per_output_frame": pf,
        "proposal": {
            "name": "masked mean-pool GRU(128) -> Linear(128,61) auxiliary intent head",
            "head_params": params_head,
            "head_param_share_pct": round(100.0 * params_head / pb["total"], 4),
            "storage_estimate": {"fp32_bytes": params_head * 4,
                                 "int8_weights_plus_int32_bias_bytes": 128 * 61 + 61 * 4,
                                 "note": "weight 128x61 int8 = 7,808 B; bias 61 int32 = 244 B; "
                                         "scales/zero-points negligible if weight per-tensor"},
            "loss": "L = L_CTC(character, primary) + lambda * CE(61 intents) with lambda=0.1; "
                    "enable CE only on rows with a known intent label (synthetic target rows), "
                    "public aux rows use CTC only; ignore_index for missing labels",
            "pooling": "masked mean over valid conv/BiGRU frames (ceil(T/2) for X1 strides [2,1]); "
                       "padding frames excluded using true lengths",
            "inference_policy": "character CTC remains primary; auxiliary head is a low-cost training "
                                "regularizer (optional later soft reranking/topic prior after calibration); "
                                "never hard-route by ground-truth intent, never replace CTC rejection/clarification",
        },
        "macs_table": table,
        "prototype_check": {
            "batch": 2, "input_frames": lengths, "gru_out_shape": list(gru_out.shape),
            "valid_conv_frames": valid, "intent_logits_shape": list(ilogits.shape),
            "loss_finite": bool(torch.isfinite(loss)), "grads": grads,
            "existing_train2_intent_aux_shape_test": old_bug,
            "note": "Existing 013 train2.py --z-b intent_aux builds Linear(2*h, 61) but feeds "
                    "mean of 29-dim CTC logits; shape mismatch confirms that switch was never trainable. "
                    "This proposal instead pools the 128-dim GRU output before fc.",
        },
    }
    (HERE / "AUX_HEAD_029.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print(json.dumps({"head_params": params_head, "share_pct": out["proposal"]["head_param_share_pct"],
                      "macs_table": table, "prototype_check": out["prototype_check"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
