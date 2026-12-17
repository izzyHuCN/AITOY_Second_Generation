#!/usr/bin/env python3
"""Stop only the verified 035 instance launched by start_035.py; never touch 034."""
import argparse, datetime, json, os, signal, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "out" / "PC_SERVER_035.json"
SERVICE = "aitoy.035.harness_d.local_server.v1"
def health(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/health", timeout=1.5) as r: return json.load(r)
    except Exception: return None
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--timeout", type=float, default=5.0); args = ap.parse_args()
    if not STATE.exists(): print("AITOY035_LOCAL_UI_NOT_RUNNING (no state file)"); return 0
    rec = json.loads(STATE.read_text(encoding="utf-8"))
    port = int(rec.get("port", 0)); pid = int(rec.get("pid", 0)); token = rec.get("instance_token"); url = rec.get("url", "")
    if port == 18734 or port <= 0 or pid <= 0: print("Refused: state does not describe an allowed 035 random-loopback instance."); return 2
    h = health(url)
    if h is None:
        print("Health endpoint is not reachable. PID not killed; state kept for manual inspection: " + str(STATE)); return 2
    if h.get("schema") != SERVICE or h.get("status") != "ok" or h.get("pid") != pid or not token or h.get("instance_token") != token:
        print("Refused: live health does not match our PID/token/service. Nothing killed; state kept."); return 2
    if os.name == "nt":
        cp = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True, timeout=10)
        if cp.returncode != 0: print("taskkill did not confirm termination; state kept. " + (cp.stderr or cp.stdout).strip()); return 2
    else: os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        if health(url) is None: break
        time.sleep(0.15)
    else: print("Stop sent but health still answers; state kept."); return 2
    STATE.unlink(); print("AITOY035_LOCAL_UI_STOPPED pid=%d port=%d" % (pid, port)); return 0
if __name__ == "__main__": raise SystemExit(main())
