"""018 ZCode-A · corrected re-audit of the 015/016/017 sampled data.

The 017 audit compared a sample's PCM hash with a set keyed by the FILE hash, so its
"0 blocked hits" was wrong. Here every comparison is done in its own hash domain:

  * file SHA256 of the sampled wav  vs  file-SHA sets (371 technical, 539 pending,
    BLOCKED.jsonl, 1,207 banned old-synth, 158 cross-batch isolation);
  * PCM SHA256                      vs  only rows that actually carry a PCM hash.

Also re-hashes every unique sampled file, so missing-file / drift claims are re-proven,
not copied.
"""
import csv
import hashlib
import json
import sys
import wave
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
ADM = D / "013" / "ZCode-C" / "admission"
V15 = D / "015" / "ZCode-A" / "trainpkg_v5"
V16 = D / "016" / "ZCode-A"
V17 = D / "017" / "ZCode-A"

LOGS = {
    "015_c1401": V15 / "logs" / "c1401_v5.jsonl",
    "015_t1401": V15 / "logs" / "t1401_v5.jsonl",
    "015_c1402": V15 / "logs" / "c1402_v5.jsonl",
    "015_t1402": V15 / "logs" / "t1402_v5.jsonl",
    "016_m1401": V16 / "logs" / "m1401.jsonl",
    "016_m1402": V16 / "logs" / "m1402.jsonl",
    "017_k1401": V17 / "logs" / "k1401.jsonl",
    "017_p1401": V17 / "logs" / "p1401.jsonl",
    "017_k1402": V17 / "logs" / "k1402.jsonl",
    "017_p1402": V17 / "logs" / "p1402.jsonl",
}


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha_pcm(p):
    with wave.open(str(p), "rb") as w:
        raw = w.readframes(w.getnframes())
    return hashlib.sha256(np.frombuffer(raw, dtype=np.int16).tobytes()).hexdigest()


def main():
    blocked = jsonl(ADM / "BLOCKED.jsonl")
    tech371 = csvrows(ADM / "CONFLICTS_371.csv")
    pend539 = csvrows(ADM / "CONFLICTS_539.csv")
    ban1207 = csvrows(D / "012R_总控复核" / "004_复核隔离.csv")
    iso158 = csvrows(D / "012R_跨批隔离清单.csv")

    # domain-separated sets
    sb = {"file": {r["sha256"] for r in blocked},
          "pcm": {r["pcm_sha256"] for r in blocked if r.get("pcm_sha256")}}
    s371 = {"file": {r["sha256"] for r in tech371}, "pcm": set()}
    s539 = {"file": {r["sha256"] for r in pend539}, "pcm": set()}
    s1207 = {"file": {r["sha256"] for r in ban1207}, "pcm": set()}
    s158 = {"file": {r.get("wav_sha256") or r.get("sha256") for r in iso158},
            "pcm": {r.get("pcm_sha256") for r in iso158 if r.get("pcm_sha256")}}
    meta539 = {r["sha256"]: r for r in pend539}
    meta371 = {r["sha256"]: r for r in tech371}

    unique = {}
    per_run = {}
    visits = Counter()
    step_count = {}
    for name, lg in LOGS.items():
        rows = [r for r in jsonl(lg) if r.get("event") == "step"] if lg.exists() else []
        step_count[name] = len(rows)
        for r in rows:
            for s in r["ordered_samples"]:
                unique[(s["kind"], s["id"])] = s
                visits[name] += 1
        per_run[name] = {"steps": len(rows), "samples": sum(len(r["ordered_samples"]) for r in rows)}

    missing, drift, hits = [], [], defaultdict(list)
    for (kind, sid), s in unique.items():
        p = Path(s["path"])
        if not p.exists():
            missing.append({"kind": kind, "id": sid, "path": str(p)})
            continue
        fsha = sha_file(p)
        psha = sha_pcm(p)
        if psha != s["pcm_sha256"]:
            drift.append({"kind": kind, "id": sid, "logged": s["pcm_sha256"][:12],
                          "recomputed": psha[:12], "file_sha256": fsha[:12]})
        for label, sets in (("blocked", sb), ("tech371", s371), ("pending539", s539),
                            ("ban1207", s1207), ("iso158", s158)):
            if fsha in sets["file"] or psha in sets["pcm"]:
                hits[label].append({"kind": kind, "id": sid, "file_sha256": fsha,
                                    "pcm_sha256": psha,
                                    "domain": "file" if fsha in sets["file"] else "pcm",
                                    "target": (meta539.get(fsha) or meta371.get(fsha) or {}).get("target_id")})

    # same wav sampled under two ids / duplicate PCM families
    by_fsha, by_psha = defaultdict(set), defaultdict(set)
    for (kind, sid), s in unique.items():
        p = Path(s["path"])
        if p.exists():
            by_fsha[sha_file(p)].add(f"{kind}:{sid}")
    dup_f = {k: sorted(v) for k, v in by_fsha.items() if len(v) > 1}

    out = {
        "task": "018 ZCode-A", "kind": "audit017_fixed", "fix": "file/PCM hash domains separated",
        "runs": per_run, "steps_total": sum(step_count.values()),
        "unique_samples": len(unique), "by_kind": dict(Counter(k[0] for k in unique)),
        "missing_files": missing, "pcm_drift": drift,
        "hits": {k: v for k, v in hits.items()},
        "hit_count_by_run_kind": {k: dict(Counter(x["kind"] for x in v)) for k, v in hits.items()},
        "sets": {"blocked": len(sb["file"]), "tech371": len(s371["file"]),
                 "pending539": len(s539["file"]), "ban1207": len(s1207["file"]),
                 "iso158": len(s158["file"]), "blocked_pcm_rows": len(sb["pcm"])},
        "duplicate_file_samples": dup_f,
        "note_017": "017's line 99-100 used PCM hashes against a file-keyed set; "
                    "this run replaces it with the two domains above.",
    }
    (HERE / "AUDIT_017_FIXED.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("steps_total", "unique_samples", "by_kind")}, ensure_ascii=False))
    print("missing", len(missing), "drift", len(drift), "dup_file", len(dup_f))
    for k, v in hits.items():
        print(k, len(v), dict(Counter(x["kind"] for x in v)),
              "by_run", dict(Counter(r for r, n in per_run.items() if n["steps"])))
    # per-run hits for the four 017 arms, the number the controller quoted
    for name, lg in LOGS.items():
        if not lg.exists():
            continue
        file_set = set()
        for r in (x for x in jsonl(lg) if x.get("event") == "step"):
            for s in r["ordered_samples"]:
                if s["kind"] in ("synth", "public", "pair") and Path(s["path"]).exists():
                    file_set.add(sha_file(Path(s["path"])))
        print(name, "pending hits", len(file_set & s539["file"]),
              "tech hits", len(file_set & s371["file"]),
              "blocked hits", len(file_set & sb["file"]))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
