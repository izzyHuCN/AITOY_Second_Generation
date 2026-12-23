"""093-A final projection: board commit time (recorded) minus the earlier commit
time the same front-end can reach under the early rule (host emulation of the
identical producer policy). Projection only, never a measurement."""
import csv, json
from pathlib import Path

A = Path(__file__).resolve().parents[2]
BUILD = A / "work/build"
TARGET = 1800.0

def main():
    board = json.loads((BUILD / "board_timeline.json").read_text(encoding="utf8"))["rows"]
    tests = json.loads((BUILD / "tests.json").read_text(encoding="utf8"))["span_policy"]
    base = {r["sample"]: r for r in tests["early0"]}
    early = {r["sample"]: r for r in tests["early1"]}
    out = []
    for row in board:
        i = row["sample"]
        b, e = base[i], early[i]
        full_b = [c for c in b["chunks"] if c["rows"] == 16]
        full_e = [c for c in e["chunks"] if c["rows"] == 16]
        if not full_b or row["trial_publish_rel_ms"] is None:
            out.append(dict(sample=i, frames=row["frames"], ready_ms=row["ready_ms"],
                            board_commit_rel_ms=None, emu_base_rel_ms=None, emu_early_rel_ms=None,
                            gain_ms=0.0, upper_gain_ms=0.0, projected_ready_ms=row["ready_ms"],
                            projected_ready_upper_ms=row["ready_ms"],
                            must_save_ms=row["must_save_ms"], projected_must_save_ms=row["must_save_ms"],
                            note="no full 16-row chunk on the critical path"))
            continue
        lb = full_b[-1]["publish_ms_rel"]
        le = full_e[-1]["publish_ms_rel"]
        board_commit = row["trial_publish_rel_ms"]
        policy = max(0.0, lb - le)                      # effect of the rule in the emulated producer
        upper = max(0.0, board_commit - le)             # if the board commit really was the trial span
        gain = policy
        note = ""
        if abs(lb - board_commit) > 60:
            note = "emulation baseline differs from the board by %.0f ms (inference task busy or discard); projection uncertain" % (board_commit - lb)
        out.append(dict(sample=i, frames=row["frames"], ready_ms=row["ready_ms"],
                        board_commit_rel_ms=board_commit, emu_base_rel_ms=lb, emu_early_rel_ms=le,
                        gain_ms=round(gain, 1), upper_gain_ms=round(upper, 1),
                        projected_ready_ms=round(row["ready_ms"] - gain, 1),
                        projected_ready_upper_ms=round(row["ready_ms"] - upper, 1),
                        must_save_ms=row["must_save_ms"],
                        projected_must_save_ms=round(max(0.0, row["ready_ms"] - gain - TARGET), 1),
                        note=note.strip()))
    slow = max(out, key=lambda r: r["ready_ms"])
    summary = dict(target_ms=TARGET,
                   under_now=sum(1 for r in out if r["ready_ms"] < TARGET),
                   under_projected=sum(1 for r in out if r["projected_ready_ms"] < TARGET),
                   under_projected_upper=sum(1 for r in out if r["projected_ready_upper_ms"] < TARGET),
                   slowest=dict(sample=slow["sample"], ready_ms=slow["ready_ms"],
                                must_save_ms=slow["must_save_ms"], gain_ms=slow["gain_ms"],
                                projected_ready_ms=slow["projected_ready_ms"],
                                projected_must_save_ms=slow["projected_must_save_ms"]),
                   residual_over_target=[dict(sample=r["sample"], over_ms=r["projected_must_save_ms"])
                                        for r in out if r["projected_must_save_ms"] > 0])
    with (BUILD / "board_projection.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    (BUILD / "board_projection.json").write_text(json.dumps(dict(summary=summary, rows=out), indent=2, ensure_ascii=False), encoding="utf8")
    for r in out:
        print(r["sample"], r["frames"], "ready", r["ready_ms"], "commit", r["board_commit_rel_ms"],
              "emu", r["emu_base_rel_ms"], "->", r["emu_early_rel_ms"], "gain", r["gain_ms"],
              "proj", r["projected_ready_ms"], "left", r["projected_must_save_ms"], r["note"])
    print(json.dumps(summary, ensure_ascii=False))

if __name__ == "__main__":
    main()
