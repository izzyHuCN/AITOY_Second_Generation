"""035 ZCode-A · strict audit of F20000 public checkpoint, vocab, normalization,
strides, file/state SHA and Q/replay20.csv expected metrics."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common35 as C  # noqa: E402

D = C.D
Q = C.Q
PUB = D / "032_总控验收" / "public33"


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    torch.set_num_threads(1)
    problems = []
    checks = {}
    file_sha = C.sha_file(C.F20000_PATH)
    checks["file_sha256"] = file_sha
    checks["file_sha_ok"] = file_sha == C.F20000_FILE_SHA
    cloud = json.loads((D / "034" / "ZCode-B" / "results" / "CLOUD_RUN_034.json").read_text(encoding="utf-8"))
    cloud_file = cloud.get("local_artifacts", {}).get("checkpoint_hashes", {}).get("f20000.pt")
    checks["cloud_file_sha256"] = cloud_file
    checks["file_sha_cloud_ok"] = file_sha == cloud_file
    ck = torch.load(str(C.F20000_PATH), map_location="cpu", weights_only=True)
    model = C.build_narrow()
    model.load_state_dict(ck["model"], strict=True)
    wsha = C.weight_sha(model)
    checks["state_sha256"] = wsha
    checks["state_sha_ok"] = wsha == C.F20000_STATE_SHA
    checks["params"] = model.config()
    checks["params_ok"] = (model.config()["params"] == 109629 and model.config()["c1"] == 64
                           and model.config()["c2"] == 96 and model.config()["h"] == 64)
    checks["strides"] = model.config()["strides"]
    checks["strides_ok"] = list(model.config()["strides"]) == [2, 1]
    checks["vocab_size_29"] = model.config()["vocab"] == 29
    checks["step"] = ck.get("step")
    checks["package_marker"] = ck.get("package_marker")
    checks["pipeline_hash"] = ck.get("pipeline_hash")
    checks["manifest_sha256"] = ck.get("manifest_sha256")
    checks["seed"] = ck.get("seed")
    checks["batch_size"] = ck.get("batch_size")
    checks["lr"] = ck.get("lr")
    checks["meta_ok"] = (ck.get("step") == 20000 and ck.get("package_marker") == "pure_public_033_x1_full"
                         and ck.get("pipeline_hash") == C.PIPE_HASH
                         and ck.get("manifest_sha256") == C.F20000_MANIFEST_SHA
                         and ck.get("seed") == 20261215 and ck.get("batch_size") == 4
                         and ck.get("lr") == 0.0001)
    xck = torch.load(str(C.T22.X1), map_location="cpu", weights_only=True)
    xkeys = {k: tuple(v.shape) for k, v in xck["model"].items()}
    fkeys = {k: tuple(v.shape) for k, v in ck["model"].items()}
    checks["keys_shapes_equal_x1"] = xkeys == fkeys
    MX = load_mod("public33_model_x1_035", PUB / "model_x1.py")
    m_pub = MX.CTCNet()
    m_pub.load_state_dict(ck["model"], strict=True)
    m_pub.eval()
    PF = load_mod("public33_frontend_035", PUB / "frontend.py")
    ctc = C.T22.ctcscore
    vindex = {r["v_id"]: r for r in [json.loads(l) for l in
              (D / "harness-desktop-005" / "corpus" / "v_index.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]}
    checks["vocab_equal"] = list(PF.VOCAB) == list(ctc.VOCAB)
    checks["vocab_public"] = list(PF.VOCAB)
    checks["vocab_encode_1000_mismatch"] = sum(
        1 for r in vindex.values() if list(PF.encode(r["text"])) != list(ctc.encode(r["text"])))
    checks["vocab_encode_lib_mismatch"] = sum(
        1 for t in C.CORE.lib if list(ctc.encode(t)) != list(PF.encode(t)))
    pipe = json.loads((PUB / "pipeline.json").read_text(encoding="utf-8"))
    checks["public_pipeline_param_hash"] = pipe.get("param_hash")
    checks["pipeline_equal_007"] = (pipe.get("param_hash") == C.PIPE_HASH and
                                    json.dumps(pipe, sort_keys=True) ==
                                    json.dumps(json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8")), sort_keys=True))
    P7 = C.CORE.P7
    sample = C.U32.E27.human_items("S02")[:8]
    fdiff = []
    shape_ok = True
    for it in sample:
        f1 = P7.process(it["pcm"], pipe)["feat"]
        f2 = PF.process(it["pcm"], pipe)["feat"]
        if tuple(f1.shape) != tuple(f2.shape):
            shape_ok = False
            continue
        fdiff.append(float((f1.float() - f2.float()).abs().max()))
    checks["feature_shape_ok"] = shape_ok
    checks["feature_max_abs_diff_samples8"] = max(fdiff) if fdiff else None
    checks["feature_equal_1e-5"] = bool(shape_ok and fdiff and max(fdiff) < 1e-5)
    g = torch.Generator().manual_seed(5)
    md = []
    for T in (31, 100, 301):
        feat = torch.randn(T, 40, generator=g) * 0.5
        with torch.no_grad():
            l1 = model(feat.transpose(0, 1).unsqueeze(0))[0]
            l2 = m_pub(feat.transpose(0, 1).unsqueeze(0))[0]
            md.append(float((l1 - l2).abs().max()))
            if l1.shape[0] != (T + 1) // 2:
                problems.append({"issue": "frame_len", "T": T, "out": int(l1.shape[0])})
    checks["model_vs_public_max_abs_logits"] = max(md)
    checks["model_vs_public_exact_or_tiny"] = max(md) < 1e-6
    checks["conv_len_301"] = [model.conv_len(301), C.T22.conv_len(301), 151]
    checks["conv_len_ok"] = all(model.conv_len(T) == (T + 1) // 2 for T in range(1, 1000))
    qfile = Q / "replay20.csv"
    checks["q_replay20_sha256"] = C.sha_file(qfile)
    qsha = {}
    for line in (Q / "SHA256.txt").read_text(encoding="utf-8-sig").splitlines():
        p = line.split()
        if len(p) >= 2 and len(p[0]) == 64:
            qsha[p[-1]] = p[0].lower()
    checks["q_replay20_listed_sha256"] = qsha.get("replay20.csv")
    checks["q_replay20_sha_ok"] = checks["q_replay20_sha256"] == qsha.get("replay20.csv")
    rows = C.csvrows(qfile)
    by_g = {}
    for x in rows:
        g_ = by_g.setdefault(x["group"], {"n": 0, "hit": 0, "exact": 0, "actions": {}})
        g_["n"] += 1
        g_["hit"] += int(x["hit"])
        g_["exact"] += int(x["exact"])
        g_["actions"][x["action"]] = g_["actions"].get(x["action"], 0) + 1
    checks["q_replay20_summary"] = by_g
    target_hit = sum(int(x["hit"]) for x in rows if x["group"] in ("S01", "S02", "S03", "S04"))
    target_exact = sum(int(x["exact"]) for x in rows if x["group"] in ("S01", "S02", "S03", "S04"))
    conf_ok = sum(1 for x in rows if x["group"] in ("S01", "S02", "S03", "S04")
                  and x["action"] == "confirm" and x["hit"] == "1")
    conf_err = sum(1 for x in rows if x["group"] in ("S01", "S02", "S03", "S04")
                   and x["action"] == "confirm" and x["hit"] == "0")
    checks["q_replay20_target4_hit"] = target_hit
    checks["q_replay20_target4_exact"] = target_exact
    checks["q_replay20_target4_confirm_ok"] = conf_ok
    checks["q_replay20_target4_confirm_err"] = conf_err
    checks["q_replay20_expected_586_542_226_6"] = (target_hit == 586 and target_exact == 542
                                                   and conf_ok == 226 and conf_err == 6)
    checks["q_replay20_total_hit"] = sum(int(x["hit"]) for x in rows)
    checks["q_replay20_total_exact"] = sum(int(x["exact"]) for x in rows)
    for k, ok in (("file_sha_ok", checks["file_sha_ok"]), ("file_sha_cloud_ok", checks["file_sha_cloud_ok"]),
                  ("state_sha_ok", checks["state_sha_ok"]), ("params_ok", checks["params_ok"]),
                  ("strides_ok", checks["strides_ok"]), ("meta_ok", checks["meta_ok"]),
                  ("keys_shapes_equal_x1", checks["keys_shapes_equal_x1"]),
                  ("vocab_equal", checks["vocab_equal"]),
                  ("vocab_encode_1000_mismatch", checks["vocab_encode_1000_mismatch"] == 0),
                  ("vocab_encode_lib_mismatch", checks["vocab_encode_lib_mismatch"] == 0),
                  ("pipeline_equal_007", checks["pipeline_equal_007"]),
                  ("feature_equal_1e-5", checks["feature_equal_1e-5"]),
                  ("model_vs_public_exact_or_tiny", checks["model_vs_public_exact_or_tiny"]),
                  ("conv_len_ok", checks["conv_len_ok"]),
                  ("q_replay20_sha_ok", checks["q_replay20_sha_ok"]),
                  ("q_replay20_expected_586_542_226_6", checks["q_replay20_expected_586_542_226_6"])):
        if not ok:
            problems.append({"issue": k})
    out = {"task": "035 ZCode-A", "kind": "audit_f20000", "checks": checks,
           "problems": problems, "all_ok": not problems}
    (HERE / "F20000_AUDIT_035.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "problems": problems, "file_sha": file_sha,
                      "state_sha": wsha, "params": model.config()["params"],
                      "feature_diff": checks["feature_max_abs_diff_samples8"],
                      "model_pub_diff": checks["model_vs_public_max_abs_logits"],
                      "target4": [target_hit, target_exact, conf_ok, conf_err],
                      "total_hit": checks["q_replay20_total_hit"],
                      "total_exact": checks["q_replay20_total_exact"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
