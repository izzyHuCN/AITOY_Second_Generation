"""029 ZCode-A · cost/time estimate helper for a future authorized youyun GPU trial.

No network, no billing API. Price/hour and measured sec/step must be filled by the
operator from the provider console and a measured smoke run; default GPU numbers
are only labeled illustrative estimates.
"""
import argparse
import json


def estimate(steps, batch, sec_per_step, feature_prep_s, transfer_s, overhead_s,
             price_per_hour, safety_margin):
    train_s = steps * sec_per_step
    subtotal_s = feature_prep_s + train_s + transfer_s + overhead_s
    total_s = subtotal_s * (1.0 + safety_margin)
    return {"steps": steps, "batch": batch, "sec_per_step": sec_per_step,
            "train_s": round(train_s, 2), "feature_prep_s": feature_prep_s,
            "transfer_s": transfer_s, "overhead_s": overhead_s,
            "safety_margin": safety_margin, "total_s": round(total_s, 2),
            "total_minutes": round(total_s / 60.0, 2),
            "price_cny_per_hour": price_per_hour,
            "cost_cny": round(total_s / 3600.0 * price_per_hour, 4),
            "formula": "cost = (feature_prep_s + steps*sec_per_step + transfer_s + overhead_s) * (1+margin) / 3600 * price_cny_per_hour"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=2000)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--sec-per-step", type=float, default=None)
    ap.add_argument("--feature-prep-s", type=float, default=1800.0)
    ap.add_argument("--transfer-s", type=float, default=1800.0)
    ap.add_argument("--overhead-s", type=float, default=1800.0)
    ap.add_argument("--price-per-hour", type=float, default=2.15)
    ap.add_argument("--safety-margin", type=float, default=0.25)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.sec_per_step is not None:
        main_est = estimate(args.steps, args.batch, args.sec_per_step, args.feature_prep_s,
                            args.transfer_s, args.overhead_s, args.price_per_hour, args.safety_margin)
    else:
        main_est = None
    scenarios = []
    for steps in (20, 200, 2000):
        for sec in (0.05, 0.10, 0.20):
            scenarios.append(estimate(steps, args.batch, sec, args.feature_prep_s,
                                      args.transfer_s, args.overhead_s, args.price_per_hour, args.safety_margin))
    out = {
        "task": "029 ZCode-A", "kind": "cost_estimate",
        "warning": "Illustrative only. price_per_hour default 2.15 CNY/h is from an earlier 2026-12-10 record, "
                   "not a live quote; measure sec_per_step on the actual authorized host before estimating. "
                   "No instance was launched or billed by this script.",
        "inputs": {"price_per_hour": args.price_per_hour, "safety_margin": args.safety_margin,
                   "feature_prep_s": args.feature_prep_s, "transfer_s": args.transfer_s,
                   "overhead_s": args.overhead_s, "batch": args.batch},
        "main": main_est,
        "scenarios_illustrative": scenarios,
        "shutdown_rule": "set deadline before start; leave >=10 min for save/verify/shutdown; "
                         "if provider shutdown button is unavailable, ask the user (do not use alternate destructive paths).",
    }
    if args.out:
        open(args.out, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
