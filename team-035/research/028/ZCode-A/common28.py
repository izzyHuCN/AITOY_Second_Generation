"""028 ZCode-A shared frozen-input helpers.

Fixed models: 022 F (X1 109,629 params; S01-03 from 022/ZCode-A runs, S04 from
020/Codex/cached/redo p1401/p1402, the same checkpoints used by the frozen
022F evaluation CSVs) and 024/025 C250 (250,461 params, 8 folds).
Reference float top-3/new rows are the verified 023/024/025 CSVs with the
chosen peak04 rule reconstructed as: wide(0.005) row when trigger and peak<0.04,
otherwise cfg0(0.02) orig row.
"""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
Q = D / "027_总控验收"

Q_FILES = {
    "028_任务单.md": "148297154ef92d1e5c513cd6fdf0281bd33345b2fd9734dd9fdac333423a9346",
    "验收.md": "d735061839394741f9d1563e8fd266cae62f5d4d6df2f232dd222c0123c9c26c",
    "fast.cpp": "3dd01ec9fd3530abece5efed747d9c926502509e6ec5698c6c80d79c34db4be3",
    "fast.dll": "64b456a88345cd3c9b4c2e987d18cbaf917801f27b2d4a742e44dd7ee451ed01",
    "screen27.py": "1e90df5f3205e9be8e4b0437f67d749bef7f22daccf76608045ebf62b9e79bc3",
    "replay27.py": "b22f160e3b7050084aacdeaa72dfc118a4e743766de2f37d6a46e3131346ff34",
}
X1_SHA = "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82"


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def verify_q():
    out = {}
    for name, want in Q_FILES.items():
        p = Q / name
        got = sha_file(p)
        if got != want:
            raise SystemExit(f"Q hash mismatch {name}: {got} != {want}")
        out[name] = got
    return out


def model_specs(family):
    if family not in ("F", "C250"):
        raise SystemExit(f"bad family {family}")
    specs = []
    for sp in ("S01", "S02", "S03", "S04"):
        for seed in ("1401", "1402"):
            if family == "F":
                mid = f"022F_{sp}_{seed}"
                if sp == "S04":
                    ckpt = D / "020" / "Codex" / "cached" / "redo" / f"p{seed}_s400.pt"
                else:
                    ckpt = D / "022" / "ZCode-A" / "runs" / f"{sp}_{seed}_s400.pt"
                t_csv = D / "023" / "ZCode-A" / f"EVAL23_022F_{sp}_{seed}.csv"
                t_json = D / "023" / "ZCode-A" / f"EVAL23_022F_{sp}_{seed}.json"
                r_csv = D / "024" / "ZCode-A" / f"EVAL24_022F_{sp}_{seed}_r24.csv"
                r_json = D / "024" / "ZCode-A" / f"EVAL24_022F_{sp}_{seed}_r24.json"
            else:
                mid = f"C250_{sp}_{seed}"
                if sp == "S04" and seed == "1401":
                    ckpt = D / "024" / "ZCode-A" / "runs" / "C250_S04_1401_s400.pt"
                    t_csv = D / "024" / "ZCode-A" / "EVAL24_C250_S04_1401.csv"
                    t_json = D / "024" / "ZCode-A" / "EVAL24_C250_S04_1401.json"
                    r_csv = D / "024" / "ZCode-A" / "EVAL24_C250_S04_1401_r24.csv"
                    r_json = D / "024" / "ZCode-A" / "EVAL24_C250_S04_1401_r24.json"
                else:
                    ckpt = D / "025" / "ZCode-A" / "runs" / f"C250_{sp}_{seed}_s400.pt"
                    t_csv = D / "025" / "ZCode-A" / f"EVAL23_C250_{sp}_{seed}.csv"
                    t_json = D / "025" / "ZCode-A" / f"EVAL23_C250_{sp}_{seed}.json"
                    r_csv = D / "025" / "ZCode-A" / f"EVAL23_C250_{sp}_{seed}_r24.csv"
                    r_json = D / "025" / "ZCode-A" / f"EVAL23_C250_{sp}_{seed}_r24.json"
            for p in (ckpt, t_csv, t_json, r_csv, r_json):
                if not p.exists():
                    raise SystemExit(f"missing frozen input {p}")
            specs.append({"family": family, "model": mid, "speaker": sp, "seed": seed,
                          "ckpt": str(ckpt), "target_csv": str(t_csv),
                          "target_json": str(t_json), "reg_csv": str(r_csv),
                          "reg_json": str(r_json)})
    return specs


def pick_chosen(target_csv):
    """Reconstruct chosen rows from orig + peak04_wide rows."""
    rows = csvrows(target_csv)
    orig = {}
    wide = {}
    for x in rows:
        k = (x["set"], x["pcm_sha256"])
        if x["kind"] == "orig":
            if k in orig:
                raise SystemExit(f"duplicate orig {k} in {target_csv}")
            orig[k] = x
        elif x["kind"] == "peak04_wide":
            if k in wide:
                raise SystemExit(f"duplicate wide {k} in {target_csv}")
            wide[k] = x
        else:
            raise SystemExit(f"unexpected kind {x['kind']} in {target_csv}")
    out = {}
    for k, o in orig.items():
        p04 = o["peak04"] == "1"
        if p04:
            if k not in wide:
                raise SystemExit(f"missing wide row {k} in {target_csv}")
            out[k] = wide[k]
        else:
            out[k] = o
    if len(out) != len(orig):
        raise SystemExit("chosen size mismatch")
    return out, orig, wide


def load_ref(spec, which):
    """Return dict (set,pcm_sha256)->(chosen row, json weight_sha)."""
    if which == "target":
        csv_p, json_p = spec["target_csv"], spec["target_json"]
        rows = csvrows(csv_p)
        orig = {}
        wide = {}
        for x in rows:
            k = (x["set"], x["pcm_sha256"])
            if x["kind"] == "orig":
                orig[k] = x
            elif x["kind"] == "peak04_wide":
                wide[k] = x
            else:
                raise SystemExit(f"bad kind {x['kind']}")
        out = {}
        for k, o in orig.items():
            p04 = o["peak04"] == "1"
            if p04:
                if k not in wide:
                    raise SystemExit(f"missing wide {k}")
                out[k] = wide[k]
            else:
                out[k] = o
        if len(orig) != 200 or len(out) != 200:
            raise SystemExit(f"target rows {len(orig)} in {csv_p}")
    else:
        csv_p, json_p = spec["reg_csv"], spec["reg_json"]
        rows = csvrows(csv_p)
        if any(x["kind"] != "orig" for x in rows):
            raise SystemExit(f"unexpected kind in reg {csv_p}")
        out = {(x["set"], x["pcm_sha256"]): x for x in rows}
        if len(out) != 214:
            raise SystemExit(f"reg rows {len(out)} in {csv_p}")
    j = json.loads(Path(json_p).read_text(encoding="utf-8"))
    return out, j


def chosen_score_fields(row):
    return {"cand1": row["cand1"], "cand2": row["cand2"], "cand3": row["cand3"],
            "score1": float(row["score1"]), "score2": float(row["score2"]),
            "score3": float(row["score3"]), "margin": float(row["margin"]),
            "spf": float(row["spf"]), "regret": float(row["regret"]),
            "old": row.get("old", ""), "new": row["new"],
            "exact": row.get("exact", "NA"), "equiv": row.get("equiv", "NA"),
            "top3": row.get("top3", "NA")}
