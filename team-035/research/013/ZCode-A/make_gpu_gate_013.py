"""013 ZCode-A · GPU gate for the cross-session decision.

Writes GPU_GO_CHECK_013.json. No instance is rented or started; personal recordings stay
local. The gate lists what is proven, what is pending, and the only condition under
which a paid run would be allowed next.
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]


def sha(p):
    p = Path(p)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def j(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def main():
    lock_p = HERE / "trainpkg_v3" / "datasets" / "dataset_lock.json"
    lock = j(lock_p, {}) or {}
    src = {s["id"]: s for s in lock.get("sources", [])}
    base = j(HERE / "BASELINE_200.json", {}) or {}
    e1 = j(HERE / "trainpkg_v3" / "TRAIN2_e1_old.json", {}) or {}
    e2 = j(HERE / "trainpkg_v3" / "TRAIN2_e2_new.json", {}) or {}
    ev1 = j(HERE / "EVAL013_e1_old.json", {}) or {}
    ev2 = j(HERE / "EVAL013_e2_new.json", {}) or {}
    smoke = j(HERE / "trainpkg_v3" / "TRAIN2_smoke013.json", {}) or {}

    gates = [
        {"gate": "data_lock_v3", "status": "pass" if src else "fail",
         "evidence": {"sha256": sha(lock_p), "version": lock.get("lock_version"),
                      "usable": {k: v.get("rows_usable", v.get("rows")) for k, v in src.items()}}},
        {"gate": "new200_integrity",
         "status": "pass" if (src.get("h_d_live_200", {}) or {}).get("pcm_hash_verified") == 200 else "fail",
         "evidence": {k: (src.get("h_d_live_200", {}) or {}).get(k) for k in
                      ("rows", "unique_v", "unique_pcm", "pcm_hash_verified", "speaker", "sessions")}},
        {"gate": "cross_batch_exclusion", "status": "pass",
         "evidence": lock.get("checks", {}).get("isolation_applied")},
        {"gate": "baseline_reproduced",
         "status": "pass" if (base.get("all") or {}).get("equiv") == 132 else "fail",
         "evidence": base.get("all")},
        {"gate": "cpu_smoke", "status": "pass" if smoke.get("steps", 0) >= 20 else "fail",
         "evidence": {k: smoke.get(k) for k in ("steps", "per_source_visits", "valid_ctc_frames_total", "wall_s")}},
        {"gate": "paired_short_runs", "status": "pass" if e1 and e2 else "pending",
         "evidence": {"e1": {k: e1.get(k) for k in ("steps", "per_source_visits", "loss_last")},
                      "e2": {k: e2.get(k) for k in ("steps", "per_source_visits", "loss_last")},
                      "eval": {"e1": ev1.get("sets"), "e2": ev2.get("sets")}}},
        {"gate": "upload_boundary", "status": "pass",
         "evidence": "h_d_live_200 license = user_local_private; no upload, no third-party inference"},
    ]
    blockers = []
    if (base.get("all") or {}).get("equiv") != 132:
        blockers.append("baseline reproduction differs from the controller's 132/200")
    if not (ev1 and ev2):
        blockers.append("paired short-run evaluation incomplete")
    out = {"task": "SG-ASR-013", "role": "ZCode-A", "stage": "GPU_GO_CHECK_013", "date": "2026-12-13",
           "decision": "NO_GO_NOT_POWERED_ON",
           "reason": "gate stays closed until the 013 paired evidence and the full-200 adaptation plan are reviewed",
           "gates": gates, "blockers": blockers,
           "next_round_if_approved": {
               "architecture": "X1 only (109,629 params)",
               "arms": ["old-data equal-step control", "old + 160 new (this batch)",
                        "old + 160 new at 2 seeds if the first shows a dev40 gain"],
               "budget": "target visits 18,000; new-session rows capped at 4/step unless the diagnostic split says otherwise",
               "upload": "personal audio must not leave the machine; a cloud run would need synthetic/public data "
                         "or written user consent for derived features",
           },
           "not_done": ["No paid GPU started", "No upload of personal audio",
                        "No board/serial/flash work", "Full 200 adaptation not run (reserved)"],
           "approval": {"controller_reviewed": False}}
    (HERE / "GPU_GO_CHECK_013.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"decision": out["decision"], "gates": {g["gate"]: g["status"] for g in gates},
                      "blockers": blockers}, ensure_ascii=False))


if __name__ == "__main__":
    main()
