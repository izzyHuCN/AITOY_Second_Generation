"""029 ZCode-A · timed shutdown check helper (no automatic shutdown/network)."""
import argparse
import json
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=("start", "check"))
    ap.add_argument("--file", default="deadline_start.json")
    ap.add_argument("--max-minutes", type=float, default=60.0)
    ap.add_argument("--warn-minutes", type=float, default=10.0)
    ap.add_argument("--note", default="")
    args = ap.parse_args()
    p = Path(args.file)
    now = time.time()
    if args.action == "start":
        obj = {"start_epoch": now, "start_iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)),
               "max_minutes": args.max_minutes, "warn_minutes": args.warn_minutes, "note": args.note}
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(obj, ensure_ascii=False))
        return 0
    if not p.exists():
        raise SystemExit(f"missing deadline file {p}; run start first")
    obj = json.loads(p.read_text(encoding="utf-8"))
    elapsed = (now - float(obj["start_epoch"])) / 60.0
    remaining = float(obj["max_minutes"]) - elapsed
    status = "OVERDUE" if remaining <= 0 else ("WARN" if remaining <= float(obj["warn_minutes"]) else "OK")
    out = {"elapsed_minutes": round(elapsed, 2), "remaining_minutes": round(remaining, 2),
           "max_minutes": obj["max_minutes"], "warn_minutes": obj["warn_minutes"], "status": status,
           "action": ("STOP_SAVE_VERIFY_AND_SHUTDOWN_NOW" if status == "OVERDUE" else
                      ("FINISH_CHECKPOINT_AND_PREPARE_SHUTDOWN" if status == "WARN" else "CONTINUE")),
           "shutdown_note": "This helper never shuts down the host. Operator must save/verify outputs, then "
                            "shut down via provider console; if disabled, ask the user."}
    print(json.dumps(out, ensure_ascii=False))
    return 2 if status == "OVERDUE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
