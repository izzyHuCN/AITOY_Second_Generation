"""018 ZCode-A · gate refusals. No training step is started by any case.

Cases
  1 experiment arm without --pass-file
  2 experiment arm with a PASS file that covers none of the plan's V
  3 experiment arm with a PASS row whose PCM hash differs from the plan
  4 control plan with a synthetic id that is not in the clean local pool
  5 reusing an existing run_id
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
TMP = HERE / "tmp_refuse"


def run(args):
    p = subprocess.run([PY, "-I", str(HERE / "train18.py"), *map(str, args)], cwd=HERE,
                       capture_output=True, text=True, timeout=300)
    return p.returncode, (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]


def main():
    TMP.mkdir(exist_ok=True)
    plan = HERE / "plan_exp_1401.jsonl"
    ctl = HERE / "plan_control_1401.jsonl"
    first = json.loads(Path(plan).read_text(encoding="utf-8").splitlines()[0])
    v1 = first["pair_rows"][0]["V"]
    bad_pass = TMP / "pass_none.jsonl"
    bad_pass.write_text(json.dumps({"V": "V9999", "verdict": "PASS"}) + "\n", encoding="utf-8")
    wrong_pcm = TMP / "pass_wrong.jsonl"
    rows = []
    for line in Path(plan).read_text(encoding="utf-8").splitlines()[:2]:
        for r in json.loads(line)["pair_rows"]:
            rows.append({"V": r["V"], "verdict": "PASS", "pcm_sha256": "0" * 64})
    wrong_pcm.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    bad_plan = TMP / "plan_bad_synth.jsonl"
    st = json.loads(Path(ctl).read_text(encoding="utf-8").splitlines()[0])
    st["synth6"][0] = "V9999__spk999__natural"
    bad_plan.write_text(json.dumps(st, ensure_ascii=False) + "\n", encoding="utf-8")

    cases = [
        ("exp_without_pass", ["--plan", str(plan), "--arm", "exp", "--run-id", "refuse_exp_nopass",
                              "--seed", 1401, "--steps", "1"]),
        ("exp_pass_covers_none", ["--plan", str(plan), "--arm", "exp", "--run-id", "refuse_exp_none",
                                  "--seed", 1401, "--steps", "1", "--pass-file", str(bad_pass)]),
        ("exp_pass_pcm_mismatch", ["--plan", str(plan), "--arm", "exp", "--run-id", "refuse_exp_pcm",
                                   "--seed", 1401, "--steps", "1", "--pass-file", str(wrong_pcm)]),
        ("control_unknown_synth", ["--plan", str(bad_plan), "--arm", "control",
                                   "--run-id", "refuse_ctl_synth", "--seed", 1401, "--steps", "1"]),
        ("run_id_reused", ["--plan", str(ctl), "--arm", "control", "--run-id", "smoke_c1401",
                           "--seed", 1401, "--steps", "1"]),
    ]
    out = {"task": "018 ZCode-A", "kind": "refusals", "cases": {}}
    for name, args in cases:
        code, tail = run(args)
        rid = str(args[args.index("--run-id") + 1])
        made_log = (HERE / "logs" / f"{rid}.jsonl").exists()
        if name == "run_id_reused":
            hit = code != 0                       # log exists by construction
        else:
            hit = code != 0 and not made_log
        out["cases"][name] = {"exit": code, "refused": bool(hit), "tail": tail}
    out["all_hit"] = all(c["refused"] for c in out["cases"].values())
    (HERE / "REFUSALS_018.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
