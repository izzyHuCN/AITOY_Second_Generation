"""Read-only serial capture. Never writes to serial or toggles reset lines."""
import argparse
import codecs
import datetime as dt
import json
from pathlib import Path
import sys
import time
import traceback
import serial

p = argparse.ArgumentParser()
p.add_argument("--phase", required=True, choices=["baseline_current", "candidate_old"])
p.add_argument("--port", default="COM11")
p.add_argument("--seconds", type=int, default=1800)
a = p.parse_args()
base = Path(__file__).resolve().parent
stamp = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y%m%d-%H%M%S")
prefix = base / (a.phase + "-" + stamp)
status_path = prefix.with_suffix(".status.json")
raw_path = prefix.with_suffix(".serial.log")
events_path = prefix.with_suffix(".events.jsonl")
now = lambda: dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat()
status = dict(phase=a.phase, port=a.port, started_at=now(), status="opening", bytes=0,
              raw_log=str(raw_path), events=str(events_path), serial_writes=0, automatic_reset=False)
def save_status():
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
save_status()
s = serial.Serial(port=None, baudrate=115200, timeout=0.25)
s.dtr = False
s.rts = False
s.port = a.port
try:
    s.open()
    status["status"] = "capturing"
    save_status()
    print("CAPTURE_OPEN " + json.dumps(status, ensure_ascii=True), flush=True)
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    end = time.monotonic() + a.seconds
    next_status = time.monotonic() + 5
    with raw_path.open("xb") as raw, events_path.open("x", encoding="utf-8") as events:
        while time.monotonic() < end:
            data = s.read(max(1, min(s.in_waiting, 65536)))
            if data:
                raw.write(data)
                raw.flush()
                status["bytes"] += len(data)
                text = decoder.decode(data)
                events.write(json.dumps(dict(at=now(), bytes=len(data), text=text), ensure_ascii=False) + "\n")
                events.flush()
                print(text, end="", flush=True)
            if time.monotonic() >= next_status:
                save_status()
                next_status = time.monotonic() + 5
    status["status"] = "duration_elapsed"
except KeyboardInterrupt:
    status["status"] = "stopped_by_operator"
except Exception:
    status["status"] = "error"
    status["error"] = traceback.format_exc()
    prefix.with_suffix(".error.log").write_text(status["error"], encoding="utf-8")
    print(status["error"], file=sys.stderr, flush=True)
finally:
    if s.is_open:
        s.close()
    status["ended_at"] = now()
    save_status()
    print("\nCAPTURE_CLOSED " + json.dumps(status, ensure_ascii=True), flush=True)
if status["status"] == "error":
    sys.exit(1)

