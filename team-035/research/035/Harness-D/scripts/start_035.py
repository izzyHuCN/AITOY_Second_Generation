#!/usr/bin/env python3
"""Start only the 035 loopback PC demo on a new random port; never port 18734."""
import argparse, datetime, hashlib, json, os, queue, secrets, subprocess, sys, threading, time, urllib.request, webbrowser
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "out" / "PC_SERVER_035.json"
LOG = ROOT / "out" / "pc_server_035.log"
SERVER = ROOT / "scripts" / "server_035.py"
SERVICE = "aitoy.035.harness_d.local_server.v1"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def health(url):
    with urllib.request.urlopen(url.rstrip("/") + "/api/health", timeout=2.0) as r:
        return json.load(r)
def ours(rec):
    try:
        h = health(rec["url"])
        return h.get("schema") == SERVICE and h.get("status") == "ok" and h.get("pid") == rec["pid"] and bool(rec.get("instance_token")) and h.get("instance_token") == rec["instance_token"] and int(rec["port"]) != 18734
    except Exception: return False
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--no-open", action="store_true"); ap.add_argument("--port", type=int, default=0); ap.add_argument("--start-timeout", type=float, default=20.0); args = ap.parse_args()
    if args.port == 18734: raise SystemExit("Refused: port 18734 belongs to the 034 page; use a new loopback port.")
    OUT = ROOT / "out"; OUT.mkdir(exist_ok=True)
    if STATE.exists():
        try: old = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception: raise SystemExit("Existing state file is unreadable; inspect it manually. Not overwriting or killing anything.")
        if int(old.get("port", 0)) == 18734: raise SystemExit("Refused: state names port 18734.")
        if ours(old):
            print("AITOY035_LOCAL_UI_ALREADY_RUNNING " + old["url"], flush=True)
            if not args.no_open: webbrowser.open(old["url"])
            return 0
        raise SystemExit("Existing PC_SERVER_035.json does not match a healthy 035 process. Not killing by PID; inspect/remove that state manually after confirming it is stale.")
    token = secrets.token_hex(16)
    env = os.environ.copy(); env["AITOY035_INSTANCE_TOKEN"] = token; env["PYTHONDONTWRITEBYTECODE"] = "1"; env["PYTHONUTF8"] = "1"; env["HF_HUB_OFFLINE"] = "1"; env["TRANSFORMERS_OFFLINE"] = "1"
    cmd = [sys.executable, "-B", "-X", "utf8", str(SERVER), "--host", "127.0.0.1", "--port", str(args.port), "--no-open"]
    flags = int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)) | int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    with LOG.open("ab") as log:
        log.write((chr(10) + "=== 035 start " + datetime.datetime.now().astimezone().isoformat() + " ===" + chr(10)).encode("utf-8")); log.flush()
        proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log, creationflags=flags, text=True, encoding="utf-8", errors="replace")
    q = queue.Queue()
    def read_ready():
        try: q.put(proc.stdout.readline())
        except Exception as e: q.put(e)
    threading.Thread(target=read_ready, daemon=True, name="ready-reader").start()
    try: line = q.get(timeout=args.start_timeout)
    except queue.Empty:
        print("Server did not become ready in time; consult out/pc_server_035.log", flush=True); return 1
    if not isinstance(line, str) or not line.startswith("AITOY035_READY "):
        print("Server failed before READY: %r; consult out/pc_server_035.log" % (line,), flush=True); return 1
    try: ready = json.loads(line.split(" ", 1)[1])
    except Exception: print("Malformed READY line", flush=True); return 1
    url = ready["url"].rstrip("/") + "/"; port = int(ready["port"]); pid = int(ready.get("pid") or proc.pid)
    if port == 18734 or port <= 0 or ready.get("host") != "127.0.0.1": print("Refused unexpected server binding", flush=True); return 1
    rec = {"schema": "aitoy.035.harness_d.pc_server_instance.v1", "pid": pid, "port": port, "host": "127.0.0.1", "url": url, "instance_token": token, "log_rel": "out/pc_server_035.log", "server_script_sha256": sha(SERVER), "python": sys.executable, "detached": True, "ready_prefix": "AITOY035_READY"}
    if not ours(rec):
        print("Server ready line arrived but health/pid/token verification failed; not writing state", flush=True); return 1
    rec["started_at_local"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    tmp = STATE.with_suffix(".json.tmp"); tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8"); os.replace(tmp, STATE)
    print("AITOY035_LOCAL_UI_READY " + url, flush=True)
    if not args.no_open: webbrowser.open(url)
    return 0
if __name__ == "__main__": raise SystemExit(main())
