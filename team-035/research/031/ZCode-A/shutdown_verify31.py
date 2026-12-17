"""031 ZCode-A · local mock verification of cost/time caps and automatic shutdown plan.

No network/cloud operations. Simulates a provider instance with billing state to prove:
- stopping/ending the training process does NOT stop billing;
- successful provider shutdown stops billing;
- time/budget caps trigger graceful save and shutdown;
- shutdown failure leaves billing active and requires manual operator action.
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


class FakeProvider:
    def __init__(self, price_cny_per_hour=2.15, fail_shutdown=False):
        self.price = price_cny_per_hour
        self.state = "running"
        self.billing_active = True
        self.elapsed_s = 0.0
        self.fail_shutdown = fail_shutdown

    def advance(self, seconds):
        if self.state == "running":
            self.elapsed_s += seconds

    def cost(self):
        # billing is time-based while instance is running / not shut down
        return round(self.elapsed_s / 3600.0 * self.price, 6)

    def shutdown(self):
        if self.fail_shutdown:
            raise RuntimeError("simulated provider shutdown API failure")
        self.state = "stopped"
        self.billing_active = False


def simulate(name, steps, sec_per_step, max_minutes, budget_cny, do_shutdown=True,
             fail_shutdown=False, stop_after_process=False):
    p = FakeProvider(fail_shutdown=fail_shutdown)
    saved = []
    stopped_reason = "completed"
    for step in range(1, steps + 1):
        if p.elapsed_s + sec_per_step > max_minutes * 60:
            stopped_reason = "time_cap"
            break
        if p.cost() + sec_per_step / 3600.0 * p.price > budget_cny:
            stopped_reason = "budget_cap"
            break
        p.advance(sec_per_step)
        if step == 1 or step % max(1, steps // 4) == 0:
            saved.append({"step": step, "sha": hashlib.sha256(f"{name}:{step}".encode()).hexdigest()[:16]})
    process_stopped = True
    if stop_after_process:
        # process exit alone must not stop billing
        return {"name": name, "stopped_reason": "process_exit", "process_stopped": process_stopped,
                "shutdown_called": False, "provider_state": p.state,
                "billing_active": p.billing_active, "manual_required": False,
                "elapsed_s": p.elapsed_s, "cost_cny": p.cost(), "saved": saved}
    shutdown_error = None
    if do_shutdown:
        try:
            p.shutdown()
        except Exception as e:
            shutdown_error = str(e)
    return {"name": name, "stopped_reason": stopped_reason, "process_stopped": process_stopped,
            "shutdown_called": do_shutdown, "shutdown_error": shutdown_error,
            "provider_state": p.state, "billing_active": p.billing_active,
            "manual_required": bool(shutdown_error) or p.billing_active,
            "elapsed_s": round(p.elapsed_s, 2), "cost_cny": p.cost(), "saved": saved}


def main():
    out = {"task": "031 ZCode-A", "kind": "mock_shutdown_verify", "note": "local simulation only; no cloud/network"}
    a = simulate("normal_under_caps", 100, 0.5, 10, 10.0)
    out["normal_under_caps"] = a
    out["normal_under_caps_pass"] = (a["stopped_reason"] == "completed" and a["provider_state"] == "stopped"
                                     and not a["billing_active"] and not a["manual_required"])
    b = simulate("budget_cap", 1000, 1.0, 100, 0.001)
    out["budget_cap"] = b
    out["budget_cap_pass"] = (b["stopped_reason"] == "budget_cap" and b["provider_state"] == "stopped"
                              and not b["billing_active"] and len(b["saved"]) >= 1)
    c = simulate("time_cap", 1000, 1.0, 0.05, 10.0)
    out["time_cap"] = c
    out["time_cap_pass"] = (c["stopped_reason"] == "time_cap" and c["provider_state"] == "stopped"
                            and not c["billing_active"])
    d = simulate("process_exit_only", 10, 1.0, 10, 10.0, stop_after_process=True)
    out["process_exit_only"] = d
    out["process_exit_only_pass_detects_billing_continues"] = (
        d["stopped_reason"] == "process_exit" and d["billing_active"] and d["provider_state"] == "running")
    e = simulate("shutdown_failure", 10, 1.0, 10, 10.0, fail_shutdown=True)
    out["shutdown_failure"] = e
    out["shutdown_failure_pass_requires_manual"] = (
        e["manual_required"] and e["billing_active"] and e["shutdown_error"] is not None)
    checks = ["normal_under_caps_pass", "budget_cap_pass", "time_cap_pass",
              "process_exit_only_pass_detects_billing_continues", "shutdown_failure_pass_requires_manual"]
    out["checks"] = {k: out[k] for k in checks}
    out["all_ok"] = all(out[k] for k in checks)
    out["formula"] = "cost = ceil_billing(instance_active_seconds / 3600 * price_per_hour); process exit does NOT stop billing"
    (HERE / "SHUTDOWN_VERIFY_031.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": out["all_ok"], "checks": out["checks"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
