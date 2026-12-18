"""033 ZCode-A · freeze single-fold S02 result before starting S04 (task: single fold first)."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def J(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    tr = J("TRAIN33_W_S02_1401.json")
    ev = J("EVAL33_S02.json")
    emb = J("EMBED_ALIGNMENT_033.json")
    out = {
        "task": "033 ZCode-A", "kind": "S02_single_fold_interim",
        "note": "frozen after S02 training/eval and before S04 training start",
        "embedding": {"all_ok": emb["all_ok"], "max_abs_logp_diff": emb["max_abs_logp_diff"],
                      "wide_init_weight_sha256": emb["embed_meta"]["wide_init_weight_sha256"]},
        "train_W_S02_1401": {k: tr[k] for k in ("run_id", "steps", "same_stream_032C", "at_steps",
                                                 "letter_training_batch_all_steps", "three_way_asserts",
                                                 "weight_sha256_final", "wall_s", "peak_working_set_mb")},
        "eval_S02": {
            "all_ok": ev["all_ok"], "rows": ev["rows"], "three_way_asserts": ev["three_way_asserts"],
            "metrics": {k: {"target": ev["metrics"][k]["target_4fold"],
                            "regression": ev["metrics"][k]["regression_all"]}
                        for k in ev["metrics"]},
            "per_fold": ev["per_fold"],
            "paired_wide_vs_narrow": ev["paired_wide_vs_narrow"],
        },
        "S04_trained_yet": (HERE / "TRAIN33_W_S04_1401.json").exists(),
        "files_sha256": {"TRAIN33_W_S02_1401.json": sha(HERE / "TRAIN33_W_S02_1401.json"),
                         "EVAL33_S02.json": sha(HERE / "EVAL33_S02.json")},
    }
    (HERE / "S02_SINGLE_033.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    print(json.dumps({"s02_single_written": True, "S04_trained_yet": out["S04_trained_yet"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
