"""033 ZCode-A · strict gate-level X1->wide embedding alignment + trainable new links test."""
import json
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common33 as C  # noqa: E402


def gru_new_rows_grad_norm(net):
    vals = []
    for name, p in net.named_parameters():
        if p.grad is None:
            continue
        g = p.grad
        if name.startswith("gru.weight_ih") or name.startswith("gru.bias"):
            r = []
            for gate in range(3):
                o = gate * 96
                r.append(g[o + 64:o + 96].reshape(-1))
            vals.append(torch.cat(r))
        elif name.startswith("gru.weight_hh"):
            r = []
            for gate in range(3):
                o = gate * 96
                r.append(g[o + 64:o + 96, :].reshape(-1))
            vals.append(torch.cat(r))
    return float(torch.cat(vals).pow(2).sum() ** 0.5)


def fc_new_cols_grad_norm(net):
    g = net.fc.weight.grad
    return float(torch.cat([g[:, 64:96], g[:, 160:192]], dim=1).pow(2).sum() ** 0.5)


def new_connect_delta(net, init_state):
    tot = 0.0
    sd = net.state_dict()
    for name, p in net.named_parameters():
        if name.startswith("conv") or name == "fc.bias":
            continue
        if name.startswith("fc.weight"):
            d = torch.cat([sd[name][:, 64:96] - init_state[name][:, 64:96],
                           sd[name][:, 160:192] - init_state[name][:, 160:192]], dim=1)
        elif name.startswith("gru.weight_ih"):
            d = torch.cat([(sd[name][gate * 96 + 64:gate * 96 + 96] -
                            init_state[name][gate * 96 + 64:gate * 96 + 96]).reshape(-1)
                           for gate in range(3)])
        elif name.startswith("gru.weight_hh"):
            d = torch.cat([torch.cat([
                (sd[name][gate * 96:gate * 96 + 64, 64:] - init_state[name][gate * 96:gate * 96 + 64, 64:]).reshape(-1),
                (sd[name][gate * 96 + 64:gate * 96 + 96, :] - init_state[name][gate * 96 + 64:gate * 96 + 96, :]).reshape(-1)])
                for gate in range(3)])
        elif name.startswith("gru.bias"):
            d = torch.cat([(sd[name][gate * 96 + 64:gate * 96 + 96] - init_state[name][gate * 96 + 64:gate * 96 + 96])
                           for gate in range(3)])
        else:
            raise KeyError(name)
        tot += float(d.pow(2).sum())
    return tot ** 0.5


def main():
    torch.set_num_threads(1)
    problems = []
    xck = torch.load(str(C.X1), map_location="cpu", weights_only=True)
    src = xck["model"]
    narrow = C.build_narrow()
    narrow.load_state_dict(src, strict=True)
    narrow.eval()
    wide, meta = C.embed_x1_into_wide(seed=1401)
    wsd = wide.state_dict()
    exact = {
        "conv1_weight": bool(torch.equal(wsd["conv1.weight"], src["conv1.weight"])),
        "conv1_bias": bool(torch.equal(wsd["conv1.bias"], src["conv1.bias"])),
        "conv2_weight": bool(torch.equal(wsd["conv2.weight"], src["conv2.weight"])),
        "conv2_bias": bool(torch.equal(wsd["conv2.bias"], src["conv2.bias"])),
        "fc_bias": bool(torch.equal(wsd["fc.bias"], src["fc.bias"])),
        "fc_old_fwd_cols": bool(torch.equal(wsd["fc.weight"][:, 0:64], src["fc.weight"][:, 0:64])),
        "fc_old_bwd_cols": bool(torch.equal(wsd["fc.weight"][:, 96:160], src["fc.weight"][:, 64:128])),
        "fc_new_cols_zero": bool((wsd["fc.weight"][:, 64:96].abs().max() == 0) and
                                 (wsd["fc.weight"][:, 160:192].abs().max() == 0)),
    }
    for suf in ("", "_reverse"):
        oih = src[f"gru.weight_ih_l0{suf}"]
        ohh = src[f"gru.weight_hh_l0{suf}"]
        obih = src[f"gru.bias_ih_l0{suf}"]
        obhh = src[f"gru.bias_hh_l0{suf}"]
        nih = wsd[f"gru.weight_ih_l0{suf}"]
        nhh = wsd[f"gru.weight_hh_l0{suf}"]
        nbih = wsd[f"gru.bias_ih_l0{suf}"]
        nbhh = wsd[f"gru.bias_hh_l0{suf}"]
        ok = True
        for gate in range(3):
            o, n = gate * 64, gate * 96
            ok &= bool(torch.equal(nih[n:n + 64], oih[o:o + 64]))
            ok &= bool(torch.equal(nhh[n:n + 64, :64], ohh[o:o + 64]))
            ok &= bool(torch.equal(nbih[n:n + 64], obih[o:o + 64]))
            ok &= bool(torch.equal(nbhh[n:n + 64], obhh[o:o + 64]))
            ok &= bool((nhh[n:n + 64, 64:] == 0).all())
        exact[f"gru_old_gates{suf}"] = ok
    if not all(exact.values()):
        problems.append({"issue": "embedding_not_exact", "exact": exact})
    # conv_len equivalence
    lens = [1, 2, 3, 4, 5, 39, 40, 41, 100, 101, 300, 301, 302, 400, 1000]
    len_eq = {str(T): [narrow.conv_len(T), wide.conv_len(T), C.T22.conv_len(T), (T + 1) // 2]
              for T in lens}
    len_ok = all(len(set(v)) == 1 for v in len_eq.values())
    if not len_ok:
        problems.append({"issue": "conv_len_mismatch"})
    # alignment on real evalcache features + synthetic features
    evf = sorted((HERE / "evalcache").glob("*.npy"))
    feats = {}
    for p in evf[:3]:
        a = np.load(p)
        if a.ndim == 2 and a.shape[1] == 40:
            feats[f"real_{p.stem[:8]}"] = torch.tensor(a, dtype=torch.float32)
        elif a.ndim == 2 and a.shape[0] == 40:
            feats[f"real_{p.stem[:8]}"] = torch.tensor(a.T, dtype=torch.float32)
    g = torch.Generator().manual_seed(777)
    for T in (31, 100, 301):
        feats[f"syn_T{T}"] = torch.randn(T, 40, generator=g) * 0.5
    align = {}
    max_diff_all = 0.0
    for name, feat in feats.items():
        lp_n = C.forward_logp(narrow, feat)
        lp_w = C.forward_logp(wide, feat)
        if lp_n.shape != lp_w.shape:
            problems.append({"issue": "shape_mismatch", "feat": name,
                             "narrow": list(lp_n.shape), "wide": list(lp_w.shape)})
            continue
        assert lp_n.shape[0] == wide.conv_len(int(feat.shape[0]))
        diff = (lp_n - lp_w).abs()
        mx = float(diff.max())
        max_diff_all = max(max_diff_all, mx)
        arg_eq = float((lp_n.argmax(-1) == lp_w.argmax(-1)).float().mean())
        align[name] = {"Tin": int(feat.shape[0]), "Tout": int(lp_n.shape[0]),
                       "max_abs_logp_diff": mx,
                       "mean_abs_logp_diff": float(diff.mean()),
                       "argmax_equal_rate": arg_eq,
                       "allclose_1e-4": bool(torch.allclose(lp_n, lp_w, atol=1e-4, rtol=1e-4))}
        if not (mx < 1e-4 and arg_eq == 1.0):
            problems.append({"issue": "logp_alignment", "feat": name, "max": mx, "arg_eq": arg_eq})
    # new hidden nonzero at init
    feat = next(iter(feats.values()))
    with torch.no_grad():
        x = feat.transpose(0, 1).unsqueeze(0)
        y = torch.relu(wide.conv1(x))
        y = torch.relu(wide.conv2(y))
        yt = y.transpose(1, 2)
        h, _ = wide.gru(yt)
        new_h_fwd = h[0, :, 64:96]
        new_h_bwd = h[0, :, 160:192]
        hidden_new_nonzero = bool(new_h_fwd.abs().max() > 0 and new_h_bwd.abs().max() > 0)
    if not hidden_new_nonzero:
        problems.append({"issue": "new_hidden_zero"})
    # learnability test: 4 AdamW steps, check new fc cols grad step1, new GRU grad step>=2, weight delta
    net, _ = C.embed_x1_into_wide(seed=1401)
    init_state = {k: v.clone() for k, v in net.state_dict().items()}
    net.train()
    opt = torch.optim.AdamW(list(net.parameters()), lr=1e-4)
    T = 61
    x = torch.randn(40, T, generator=torch.Generator().manual_seed(123)) * 0.5
    labels = torch.tensor([2, 3, 7, 1, 15, 27], dtype=torch.long)
    steps = []
    for step in range(1, 6):
        logits = net(x.unsqueeze(0), lengths=[T])
        L = C.T22.conv_len(T)
        assert logits.shape[1] == L and logits.shape[2] == 29
        lp = logits[0, :L].log_softmax(-1).unsqueeze(1)
        loss = F.ctc_loss(lp, labels.unsqueeze(0), torch.tensor([L]), torch.tensor([len(labels)]),
                          blank=0, reduction="sum", zero_infinity=False)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        gnorm = C.grad_norm_groups(net)
        rec = {"step": step, "loss": float(loss.detach()),
               "grad_old_core_l2": gnorm["old_core_l2"],
               "grad_new_connect_l2": gnorm["new_connect_l2"],
               "fc_new_cols_grad_l2": fc_new_cols_grad_norm(net),
               "gru_new_rows_grad_l2": gru_new_rows_grad_norm(net),
               "new_connect_weight_delta_l2": new_connect_delta(net, init_state)}
        torch.nn.utils.clip_grad_norm_(list(net.parameters()), 5.0)
        opt.step()
        steps.append(rec)
    learn_ok = (steps[0]["fc_new_cols_grad_l2"] > 0 and
                steps[0]["grad_new_connect_l2"] > 0 and
                steps[1]["gru_new_rows_grad_l2"] > 0 and
                steps[-1]["new_connect_weight_delta_l2"] > 0 and
                steps[-1]["grad_new_connect_l2"] > 0)
    if not learn_ok:
        problems.append({"issue": "new_links_not_learnable", "steps": steps})
    out = {"task": "033 ZCode-A", "kind": "embed_alignment_and_learnability",
           "exact_embedding_checks": exact, "conv_len_equivalence": len_eq,
           "conv_len_ok": len_ok, "align": align, "max_abs_logp_diff": max_diff_all,
           "hidden_new_nonzero": hidden_new_nonzero,
           "learnability_steps": steps, "learnability_ok": learn_ok,
           "embed_meta": meta, "problems": problems, "all_ok": not problems}
    (HERE / "EMBED_ALIGNMENT_033.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "max_abs_logp_diff": max_diff_all,
                      "exact_ok": all(exact.values()), "hidden_new_nonzero": hidden_new_nonzero,
                      "learnability_ok": learn_ok,
                      "steps": [{k: round(v, 6) if isinstance(v, float) else v for k, v in s.items()}
                                for s in steps],
                      "param_groups": meta["param_groups"],
                      "wide_params": meta["wide_cfg"]["params"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
