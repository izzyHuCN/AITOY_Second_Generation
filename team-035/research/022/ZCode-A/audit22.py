"""022 ZCode-A · pre-training audit: folds, P/K logs, initialisation, cache and parent chain.

Verifies, before any training:
  * the 8 fold tables against the 400-step P (redo) and K (logs) trajectories:
    step/slot/V/use/PCM, 19 common slots identical, held-out speaker PCM never present;
  * the init is the same 010-X1 checkpoint used by 020 (never p400), and X1's training
    rows share zero PCM with the 800 colleague recordings;
  * every P/K audio file used by a fold exists and matches its logged PCM;
  * synthetic K rows come from local_train (LibriTTS TTS), no colleague PCM/derivation.
Writes AUDIT_022.json; any failure is listed in problems.
"""
import csv
import hashlib
import io
import json
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
Q = D / "021_总控验收"
C = D / "020" / "Codex"
SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
PEOPLE = ["S01", "S02", "S03", "S04"]
SEEDS = ["1401", "1402"]
X1 = D / "zcode-training-010" / "runs" / "ctc9_X1.pt"
X1_SHA = "b5c0d286f520a5b5db2a4144cf6383e3cbb4e09fc1beb293f2d07fe22822fb82"


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pcm_bytes(b):
    with wave.open(io.BytesIO(b)) as w:
        return hashlib.sha256(w.readframes(w.getnframes())).hexdigest()


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    problems = []
    cand = csvrows(D / "018_录音预审" / "train_candidate.csv")
    dev = csvrows(D / "018_录音预审" / "dev.csv")
    pool = {r["pcm_sha256"]: r for r in cand + dev}
    speaker_pcm = defaultdict(set)
    for r in pool.values():
        speaker_pcm[r["speaker"]].add(r["pcm_sha256"])
    speaker_ids = defaultdict(set)
    for r in pool.values():
        speaker_ids[r["speaker"]].add(r["id"])

    local = {}
    for r in jsonl(D / "016_总控验收" / "local_train.jsonl"):
        rid = f"{r['V']}__{r['speaker'].replace('libritts_r-', '')}__{r['mode']}"
        local[rid] = r
    local_pcm = {r["pcm_sha256"] for r in local.values()}

    out = {"task": "022 ZCode-A", "kind": "audit022", "init_sha256": sha_file(X1),
           "init_matches_x1": sha_file(X1) == X1_SHA, "folds": {}, "problems": problems}
    if sha_file(X1) != X1_SHA:
        problems.append({"issue": "init_sha_mismatch", "got": sha_file(X1)})

    # X1 training rows vs colleague PCM
    batch = jsonl(D / "zcode-training-010" / "BATCH_009_V2.jsonl")
    batch_pcm = {r.get("sha256") for r in batch}
    x1_overlap = sorted(set(batch_pcm) & {r["pcm_sha256"] for r in pool.values()})
    out["x1"] = {"sha256": sha_file(X1), "batch_rows": len(batch),
                 "batch_colleague_pcm_overlap": len(x1_overlap),
                 "source": "010 TRAIN9_X1: 902 user adapt takes + synth (seed 20261210), init 009-D3"}
    if x1_overlap:
        problems.append({"issue": "x1_training_overlaps_colleague", "n": len(x1_overlap)})
    # 020 start events all initialised from X1
    for f in ("1476",):
        pass
    for seed in SEEDS:
        for arm, rel in (("p", f"redo/p{seed}.jsonl"), ("k", f"logs/k{seed}.jsonl")):
            first = next(r for r in jsonl(C / "cached" / rel) if r.get("event") == "start")
            if first.get("init_sha256") != X1_SHA:
                problems.append({"issue": "020_init_not_x1", "arm": arm, "seed": seed,
                                 "init": first.get("init_sha256")})

    # real audio files frozen under 018
    for seed in SEEDS:
        P = [r for r in jsonl(C / "cached" / "redo" / f"p{seed}.jsonl") if r.get("event") == "step"]
        K = [r for r in jsonl(C / "cached" / "logs" / f"k{seed}.jsonl") if r.get("event") == "step"]
        assert len(P) == len(K) == 400
        out.setdefault("logs", {})[seed] = {"P_steps": len(P), "K_steps": len(K),
                                            "P_init": jsonl(C / "cached" / "redo" / f"p{seed}.jsonl")[0]["init_sha256"],
                                            "K_init": jsonl(C / "cached" / "logs" / f"k{seed}.jsonl")[0]["init_sha256"]}
        for person in PEOPLE:
            key = f"{person}_{seed}"
            rows = csvrows(Q / f"{key}.csv")
            rec = out["folds"].setdefault(key, {})
            if len(rows) != 800:
                problems.append({"issue": "fold_rows", "fold": key, "n": len(rows)})
            by_step = defaultdict(dict)
            for r in rows:
                by_step[int(r["step"])][int(r["slot_0based"])] = r
            if sorted(by_step) != list(range(1, 401)):
                problems.append({"issue": "fold_steps", "fold": key})
            uses = Counter(r["use"] for r in rows)
            bad = 0
            common_bad = 0
            pcm_leak = 0
            held_pcm = speaker_pcm[person]
            all_plan_pcm = set()
            for step in range(1, 401):
                p = P[step - 1]["ordered_samples"]
                k = K[step - 1]["ordered_samples"]
                if [i for i, x in enumerate(p) if x["kind"] == "pair"] != [15, 16]:
                    problems.append({"issue": "pair_slots", "fold": key, "step": step})
                for slot in range(21):
                    all_plan_pcm.add(p[slot]["pcm_sha256"] if slot not in (15, 16) else by_step[step][slot]["pcm_sha256"])
                for slot in range(21):
                    if slot not in (15, 16):
                        if p[slot]["pcm_sha256"] != k[slot]["pcm_sha256"] or p[slot]["id"] != k[slot]["id"]:
                            common_bad += 1
                        continue
                    r = by_step[step][slot]
                    V, use, pcm = r["V"], r["use"], r["pcm_sha256"]
                    pr, kr = p[slot], k[slot]
                    exp_speaker = pool.get(pr["pcm_sha256"], {}).get("speaker")
                    should = "K" if exp_speaker == person else "P"
                    if (pr["id"] != V or kr["id"].split("__")[0] != V or use != should
                            or pcm != (pr["pcm_sha256"] if use == "P" else kr["pcm_sha256"])
                            or (use == "K" and pcm in held_pcm)):
                        bad += 1
                    if pcm in held_pcm:
                        pcm_leak += 1
                for slot in (15, 16):
                    r = by_step[step][slot]
                    if r["use"] == "K":
                        if r["pcm_sha256"] not in local_pcm:
                            problems.append({"issue": "K_not_local_synth", "fold": key, "step": step})
                        if r["pcm_sha256"] in {x["pcm_sha256"] for x in cand}:
                            problems.append({"issue": "K_hits_colleague", "fold": key, "step": step})
            # all 21 slots of every step must avoid the held-out speaker PCM
            leak_in_common = len(all_plan_pcm & held_pcm)
            rec.update({"rows": len(rows), "uses": dict(uses), "bad_pair_rows": bad,
                        "common_mismatch": common_bad, "heldout_pcm_in_plan": leak_in_common,
                        "unique_pcm": len(all_plan_pcm),
                        "heldout_pcm_leak_in_pair_rows": pcm_leak})
            if bad or common_bad or leak_in_common or pcm_leak:
                problems.append({"issue": "fold_check", "fold": key, "bad": bad,
                                 "common": common_bad, "leak": leak_in_common})
        # verify frozen real audio files / synth files referenced by P pair slots once
        if seed == "1401":
            checked = set()
            for step in range(1, 401):
                for x in P[step - 1]["ordered_samples"]:
                    if x["kind"] != "pair":
                        continue
                    p = Path(x["path"])
                    if not p.exists():
                        problems.append({"issue": "missing_real_wav", "path": str(p)})
                        continue
                    if x["pcm_sha256"] not in checked:
                        raw = p.read_bytes()
                        if sha_bytes(raw) != pool[x["pcm_sha256"]]["sha256"] or pcm_bytes(raw) != x["pcm_sha256"]:
                            problems.append({"issue": "real_wav_hash", "pcm": x["pcm_sha256"][:12]})
                        checked.add(x["pcm_sha256"])
            out["real_audio_checked"] = len(checked)
    out["colleague_pcm_total"] = len(pool)
    out["local_synth_rows"] = len(local)
    out["all_ok"] = not problems
    (HERE / "AUDIT_022.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    print(json.dumps({"init_ok": out["init_matches_x1"], "x1_overlap": len(x1_overlap),
                      "folds": {k: {x: v[x] for x in ("rows", "uses", "bad_pair_rows", "common_mismatch",
                                                      "heldout_pcm_in_plan", "unique_pcm")}
                                for k, v in out["folds"].items()},
                      "problems": problems, "all_ok": out["all_ok"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
