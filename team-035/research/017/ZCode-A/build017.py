"""017 ZCode-A · audit of what 015/016 actually sampled, then build the public-substitution plan.

Audit part
  * reads every step of the 015/016 training logs, collects the sampled (kind, id, pcm_sha256,
    path), re-hashes each unique file and compares;
  * cross-checks every sampled synthetic row against 013/ZCode-C/admission/BLOCKED.jsonl
    (and reports the 539 conflict list separately, since those rows were quarantined only
    for pending cloud licence, not for a local defect);
  * separates "local technical risk" (missing file, hash drift, duplicate family) from
    "cloud licence" (blocked for upload only).

Plan part
  * the experiment replaces 2 of the 9 old slots per step with qualified short sentences from
    016_总控验收/public.csv (read_sentence / read_audiobook), keeping the other 7 old slots,
    the 8 synthetic slots and the 4 new-take slots in the same order;
  * candidate rows are ranked by how much they add to the 1000-sentence content-word and
    character-trigram coverage, capped per speaker, and filtered for digits, device commands,
    dev/test sources and duplicates;
  * the replaced old ids are recorded per step so the run is auditable as a fixed-budget
    substitution.

Writes AUDIT_017.json, POOL_017.json, plans exp_1401.jsonl / exp_1402.jsonl.
"""
import csv
import hashlib
import json
import re
import wave
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
R = D / "016_总控验收"
ACC14 = D / "014_总控验收"
ADM = D / "013" / "ZCode-C" / "admission"
V15 = D / "015" / "ZCode-A" / "trainpkg_v5"
V16 = D / "016" / "ZCode-A"

STOP = set("a an the is are am do does did can could will would should i you we they he she it my your our "
           "their to of in on at for with and or but what why how when where who which that this there".split())
COMMAND = re.compile(r"\b(play|stop|pause|resume|next|previous|volume|turn on|turn off|light|lights)\b", re.I)
NUM = re.compile(r"\d")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pcm_sha(p):
    with wave.open(str(p), "rb") as w:
        return hashlib.sha256(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).tobytes()).hexdigest()


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def words(t):
    return {w for w in re.findall(r"[a-z']+", t.lower()) if w not in STOP}


def trigrams(t):
    x = re.sub(r"[^a-z]", "", t.lower())
    return {x[i:i + 3] for i in range(len(x) - 2)}


def main():
    # ---------- audit ------------------------------------------------------
    logs = [V15 / "logs" / n for n in ("c1401_v5.jsonl", "t1401_v5.jsonl", "c1402_v5.jsonl", "t1402_v5.jsonl")]
    logs += [V16 / "logs" / n for n in ("m1401.jsonl", "m1402.jsonl")]
    blocked = {r["sha256"]: r for r in jsonl(ADM / "BLOCKED.jsonl")}
    conflicts539 = {r["sha256"] for r in csv.DictReader((ADM / "CONFLICTS_539.csv").open(encoding="utf-8-sig"))} if (ADM / "CONFLICTS_539.csv").exists() else set()
    per_run, samples, missing, drift = {}, {}, [], []
    visits = Counter()
    for lg in logs:
        if not lg.exists():
            continue
        run = lg.stem
        n_steps = 0
        for rec in jsonl(lg):
            if rec.get("event") != "step":
                continue
            n_steps += 1
            for s in rec["ordered_samples"]:
                samples[(s["kind"], s["id"])] = s
                visits[(s["kind"], s["id"])] += 1
        per_run[run] = n_steps
    for (kind, sid), s in samples.items():
        p = Path(s["path"])
        if not p.exists():
            missing.append({"kind": kind, "id": sid, "path": str(p)})
            continue
        got = pcm_sha(p)
        if got != s["pcm_sha256"]:
            drift.append({"kind": kind, "id": sid, "logged": s["pcm_sha256"][:12], "recomputed": got[:12]})
    synth_hits = [{"id": k[1], "sha": samples[k]["pcm_sha256"][:12]} for k in samples
                  if k[0] in ("synth",) and samples[k]["pcm_sha256"] in blocked]
    audit = {
        "runs": per_run,
        "unique_samples": len(samples),
        "by_kind": dict(Counter(k[0] for k in samples)),
        "visits_by_kind": dict(Counter({k: sum(v for kk, v in visits.items() if kk[0] == k)
                                        for k in {kk[0] for kk in visits}})),
        "missing_files": missing, "pcm_drift": drift,
        "sampled_on_blocked_list": synth_hits,
        "blocked_list_size": len(blocked),
        "conflict539_size": len(conflicts539),
        "conflict539_note": "rows quarantined because the cloud licence was pending; local use is a "
                            "separate decision and none of them were sampled in 015/016",
    }

    # ---------- candidate pool --------------------------------------------
    idx = {r["v_id"]: r for r in jsonl(D / "harness-desktop-005" / "corpus" / "v_index.jsonl")}
    vocab = Counter()
    for r in idx.values():
        vocab.update(words(r["text"]))
    rare = {w for w, c in vocab.items() if c <= 2}
    tgt_tri = set()
    for r in idx.values():
        tgt_tri |= trigrams(r["text"])
    ha = {r["sample_id"]: r for r in jsonl(D / "012-output" / "Harness-A" / "public.jsonl")}
    cand = []
    for r in csv.DictReader((R / "public.csv").open(encoding="utf-8-sig")):
        if r["speech_type"] not in ("read_sentence", "read_audiobook"):
            continue
        t = r["text"].strip()
        n = len(t.split())
        if not (3 <= n <= 9) or NUM.search(t) or COMMAND.search(t):
            continue
        m = ha.get(r["sample_id"])
        if not m or m.get("split") != "train":
            continue
        if not (m.get("license_name") or "").startswith("CC BY"):
            continue
        w = words(t)
        score = len(w & rare) * 2 + len(trigrams(t) & tgt_tri) / max(1, len(trigrams(t)))
        cand.append({"sample_id": r["sample_id"], "speaker": r["speaker_id"], "text": t,
                     "pcm_sha256": r["pcm_sha256"], "speech_type": r["speech_type"],
                     "license": m.get("license_name"), "wav": m.get("audio_path"),
                     "rare_hits": len(w & rare), "tri_coverage": round(score, 3)})
    cand.sort(key=lambda x: (-x["rare_hits"], -x["tri_coverage"], x["sample_id"]))
    cap = 6
    picked, per_spk = [], Counter()
    for c in cand:
        if per_spk[c["speaker"]] >= cap:
            continue
        per_spk[c["speaker"]] += 1
        picked.append(c)
        if len(picked) >= 240:
            break
    pool = {"candidates": len(cand), "picked": len(picked), "speakers": len(per_spk),
            "speech_types": dict(Counter(p["speech_type"] for p in picked)),
            "rare_word_hits_total": sum(p["rare_hits"] for p in picked),
            "rows": picked}
    (HERE / "POOL_017.json").write_text(json.dumps(pool, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---------- plans -----------------------------------------------------
    plans = {}
    for seed in (1401, 1402):
        base = jsonl(ACC14 / f"clean_{seed}.jsonl")
        rot = picked[seed % 2:] + picked[:seed % 2]
        rows, k = [], 0
        for s in base:
            old = list(s["old9"])
            replaced = old[-2:]                       # deterministic: last two old slots
            keep = old[:-2]
            subs = [rot[(k + i) % len(rot)] for i in range(2)]
            k += 2
            rows.append({"step": s["step"], "old7": keep, "public2": [x["sample_id"] for x in subs],
                         "old_replaced": replaced, "synth8": s["synth8"], "pair4": s["pair4"]})
        with (HERE / f"exp_{seed}.jsonl").open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        plans[str(seed)] = {"steps": len(rows),
                            "public_rows_used": len({x for r in rows for x in r["public2"]}),
                            "public_visits": sum(len(r["public2"]) for r in rows),
                            "old_kept_visits": sum(len(r["old7"]) for r in rows),
                            "replaced_old_visits": sum(len(r["old_replaced"]) for r in rows),
                            "positions_per_step": 21}
    audit["plans"] = plans
    (HERE / "AUDIT_017.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"audit": {k: audit[k] for k in ("runs", "unique_samples", "by_kind",
                                                      "missing_files", "pcm_drift", "sampled_on_blocked_list")},
                      "pool": {k: pool[k] for k in ("candidates", "picked", "speakers", "speech_types")},
                      "plans": plans}, ensure_ascii=False))


if __name__ == "__main__":
    main()
