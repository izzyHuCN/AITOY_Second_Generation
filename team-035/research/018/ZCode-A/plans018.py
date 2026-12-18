"""018 ZCode-A · two-seed, two-arm plans.

Per step (21 slots, order fixed):
    9 old real + 6 common synthetic + 2 paired + 4 new takes
The two arms have the SAME text sequence and order; only the 2 paired slots change
source: control = same-V synthetic row, experiment = same-V colleague recording.

  * old9 / new4 are copied verbatim from 014 clean_<seed>.jsonl;
  * the 6 common synth slots are the plan's synth8[0:6] when they resolve to a clean
    local_train row, otherwise replaced deterministically from the clean pool;
  * paired V are selected from POOL_018 (431 V) balanced by speaker and intent,
    each used once per seed, seeds offset so their 400-V sets overlap as little as
    possible (369) while the union covers all 431.

Writes plan_control_<seed>.jsonl, plan_exp_<seed>.jsonl, PLAN_018.json.
"""
import csv
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import loader5  # noqa: E402

ACC14 = D / "014_总控验收"
ADM = D / "013" / "ZCode-C" / "admission"
R = D / "018_录音预审"
MODE_PRIORITY = {"natural": 0, "fast": 1, "slow": 2}


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm_spk(s):
    return s.replace("libritts_r-", "")


def solve_pairs(queue, pre):
    """Assign paired-V occurrences to steps.

    One node per V with supply = number of occurrences; edge V->step capacity 1 iff V is
    not already in that step, so a step never gets the same V twice. Step capacity 2.
    """
    from collections import deque, Counter
    supply = Counter(queue)
    vs = sorted(supply)
    m = len(pre)
    S, V0, B, T = 0, 1, 1 + len(vs), 1 + len(vs) + m
    N = T + 1
    g = [[] for _ in range(N)]
    cap, flow = {}, {}

    def add(u, v, c):
        g[u].append(v); g[v].append(u)
        cap[(u, v)] = cap.get((u, v), 0) + c
        cap.setdefault((v, u), 0)

    for i, V in enumerate(vs):
        add(S, V0 + i, supply[V])
        for j, p in enumerate(pre):
            if V not in p["step_v"]:
                add(V0 + i, B + j, 1)
    for j in range(m):
        add(B + j, T, 2)
    total = 0
    while True:
        prev, q = {S: None}, deque([S])
        while q and T not in prev:
            u = q.popleft()
            for v in g[u]:
                if v not in prev and cap[(u, v)] > 0:
                    prev[v] = u; q.append(v)
        if T not in prev:
            break
        v, path = T, []
        while prev[v] is not None:
            u = prev[v]; path.append((u, v)); v = u
        b = min(cap[e] for e in path)
        for u, v in path:
            cap[(u, v)] -= b; cap[(v, u)] += b
            flow[(u, v)] = flow.get((u, v), 0) + b
            flow[(v, u)] = flow.get((v, u), 0) - b
        total += b
    if total != len(queue):
        raise SystemExit(f"pair assignment flow {total} != {len(queue)}")
    assign = {p["st"]["step"]: [] for p in pre}
    for i, V in enumerate(vs):
        for j, p in enumerate(pre):
            if flow.get((V0 + i, B + j), 0) == 1:
                assign[p["st"]["step"]].append(V)
    for st, got in assign.items():
        if len(got) != 2 or len(set(got)) != 2:
            raise SystemExit(f"step {st} assigned {got}")
    return assign


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default="pairs_018.jsonl")
    ap.add_argument("--prefix", default="", help="suffix added to plan/stats file names")
    args = ap.parse_args()
    pairs = jsonl(HERE / args.pairs)
    pair_by_v = {p["V"]: p for p in pairs}
    local = jsonl(D / "016_总控验收" / "local_train.jsonl")
    blocked = {r["sha256"] for r in jsonl(ADM / "BLOCKED.jsonl")}
    tech371 = {r["sha256"] for r in csvrows(ADM / "CONFLICTS_371.csv")}
    pend539 = {r["sha256"] for r in csvrows(ADM / "CONFLICTS_539.csv")}
    ban1207 = {r["sha256"] for r in csvrows(D / "012R_总控复核" / "004_复核隔离.csv")}
    iso = csvrows(D / "012R_跨批隔离清单.csv")
    iso_file = {r.get("wav_sha256") or r.get("sha256") for r in iso}
    iso_pcm = {r.get("pcm_sha256") for r in iso if r.get("pcm_sha256")}
    bad_file = blocked | tech371 | pend539 | ban1207 | iso_file

    clean_rows, by_key, by_v = [], {}, defaultdict(list)
    for r in local:
        if r["sha256"] in bad_file or r.get("pcm_sha256") in iso_pcm:
            continue
        p = Path(r["audio_path"])
        if not p.exists():
            continue
        mode = r.get("mode")
        cand = {"id": f"{r['V']}__{norm_spk(r['speaker'])}__{mode}", "V": r["V"],
                "text": r["text"], "wav": str(p), "file_sha256": r["sha256"],
                "hash_kind": "file", "mode": mode, "source": r["source"]}
        by_key[(r["V"], norm_spk(r["speaker"]), mode)] = cand
        by_v[r["V"]].append(cand)
        clean_rows.append(cand)
    for v in by_v:
        by_v[v].sort(key=lambda r: (MODE_PRIORITY.get(r["mode"], 9), r["id"]))
    clean_rows.sort(key=lambda r: r["id"])

    # balanced order: round-robin over (speaker,intent) groups
    groups = defaultdict(list)
    for v, p in pair_by_v.items():
        groups[(p["speaker"], p["intent"])].append(v)
    order = []
    keys = sorted(groups, key=lambda k: (len(groups[k]) and -len(groups[k]), k))
    for rnd in range(6):
        for k in keys:
            if rnd < len(groups[k]):
                order.append(sorted(groups[k])[rnd])
    assert len(order) == len(pairs) == len(set(order)), (len(order), len(pairs))

    # paired queues: every pool V once per seed; the second exposure (when the pool is
    # smaller than 2 x 200) is split complementarily between seeds
    n = len(order)
    if n >= 400:
        queues = {1401: order[:400], 1402: order[n - 400:]}
        queue_mode = "one_pass"
    else:
        extra = 400 - n
        queues = {1401: order + order[:extra], 1402: order + order[n - extra:]}
        queue_mode = "one_pass_plus_complementary_second"
    sets = {s: set(q) for s, q in queues.items()}

    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = loader5.CleanLoader(pipe)
    old, new = ld.target_old(), ld.new200()
    d40 = ACC14 / "留出40对照.csv"
    if not d40.exists():
        d40 = D / "013_总控验收" / "留出40对照.csv"
    diag40 = {r["题号"] for r in csvrows(d40)}
    train160 = set(new) - diag40

    report = {"task": "018 ZCode-A", "kind": "plans018", "positions": 21,
              "by_seed": {}, "pair_pool": len(pairs)}
    old_pool = set()
    for seed in (1401, 1402):
        base = jsonl(ACC14 / f"clean_{seed}.jsonl")
        assert len(base) == 200
        vset = set(sets[seed])
        rng = random.Random(seed)
        # shuffled queue; skipped conflicting V stay available for later steps
        queue = list(queues[seed])
        rng.shuffle(queue)
        pre = []
        for st in base:
            step_v = set(st["old9"]) | set(st["pair4"])
            synth6, replaced_common = [], 0
            for sid in st["synth8"][:6]:
                V = sid.split("__")[0]
                parts = sid.split("__")
                key = (V, parts[1], parts[2]) if len(parts) == 3 else None
                row = by_key.get(key) if key else None
                if row and row["V"] not in step_v:
                    synth6.append(row)
                    step_v.add(row["V"])
                else:
                    replaced_common += 1
                    for cand in clean_rows:
                        if cand["V"] in step_v:
                            continue
                        synth6.append(cand)
                        step_v.add(cand["V"])
                        break
            old_pool |= set(st["old9"])
            pre.append({"st": st, "step_v": step_v, "synth6": synth6,
                        "replaced": replaced_common})
        assign = solve_pairs(queue, pre)
        steps = []
        for item in pre:
            st = item["st"]
            steps.append({"step": st["step"], "old9": st["old9"],
                          "synth6": [r["id"] for r in item["synth6"]],
                          "pair2": assign[st["step"]], "new4": st["pair4"],
                          "replaced_common": item["replaced"],
                          "synth6_meta": [{"id": r["id"], "V": r["V"], "wav": r["wav"],
                                           "file_sha256": r["file_sha256"]} for r in item["synth6"]]})
        # write both arms: same text sequence, pair source differs
        control, exp = [], []
        for s in steps:
            pv = s["pair2"]
            ctl = [{"V": V, "kind": "pair_synth", "id": pair_by_v[V]["synth_id"],
                    "wav": pair_by_v[V]["synth_path"],
                    "file_sha256": pair_by_v[V]["synth_file_sha256"],
                    "pcm_sha256": pair_by_v[V]["synth_pcm_sha256"], "text": pair_by_v[V]["text"]}
                   for V in pv]
            ex = [{"V": V, "kind": "pair_real", "id": V, "member": pair_by_v[V]["real_member"],
                   "wav": pair_by_v[V]["real_file"], "file_sha256": pair_by_v[V]["real_file_sha256"],
                   "pcm_sha256": pair_by_v[V]["real_pcm_sha256"], "text": pair_by_v[V]["text"]}
                  for V in pv]
            common = {"step": s["step"], "old9": s["old9"], "synth6": s["synth6"],
                      "new4": s["new4"], "replaced_common": s["replaced_common"]}
            control.append({**common, "pair2": pv, "pair_rows": ctl})
            exp.append({**common, "pair2": pv, "pair_rows": ex})
        for name, rows in (("control", control), ("exp", exp)):
            with (HERE / f"plan_{name}_{seed}{args.prefix}.jsonl").open("w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        # text sequence equality check
        text_of_synth = {r["id"]: r["text"] for r in clean_rows}
        for a, b in zip(control, exp):
            ta = ([old[v]["text"] for v in a["old9"]] + [text_of_synth[x] for x in a["synth6"]]
                  + [r["text"] for r in a["pair_rows"]] + [new[v]["text"] for v in a["new4"]])
            tb = ([old[v]["text"] for v in b["old9"]] + [text_of_synth[x] for x in b["synth6"]]
                  + [r["text"] for r in b["pair_rows"]] + [new[v]["text"] for v in b["new4"]])
            assert ta == tb, f"text order differs at step {a['step']}"
            assert len(ta) == 21
        counts = Counter(x for s in steps for x in s["pair2"])
        report["by_seed"][str(seed)] = {
            "steps": len(steps), "pair_unique": len(counts),
            "pair_visits": sum(counts.values()),
            "pair_reuse_max": max(counts.values()),
            "pair_visits_by_speaker": dict(Counter(pair_by_v[v]["speaker"] for v in counts)),
            "common_synth_replaced": sum(s["replaced_common"] for s in steps),
            "old_visits": sum(len(s["old9"]) for s in steps),
            "new_visits": sum(len(s["new4"]) for s in steps),
            "old_unique": len({v for s in steps for v in s["old9"]}),
            "new_unique": len({v for s in steps for v in s["new4"]}),
            "pair_set_speakers": dict(Counter(pair_by_v[v]["speaker"] for v in sets[seed])),
            "pair_set_intents": len({pair_by_v[v]["intent"] for v in sets[seed]}),
        }
    a, b = set(sets[1401]), set(sets[1402])
    e1, e2 = Counter(queues[1401]), Counter(queues[1402])
    extras = {s: [v for v, c in e.items() if c > 1] for s, e in ((1401, e1), (1402, e2))}
    report["seed_overlap"] = {"seed1401_unique": len(a), "seed1402_unique": len(b),
                              "unique_intersection": len(a & b), "unique_union": len(a | b),
                              "second_exposure_1401": len(extras[1401]),
                              "second_exposure_1402": len(extras[1402]),
                              "second_exposure_overlap": len(set(extras[1401]) & set(extras[1402])),
                              "queue_mode": queue_mode, "pool_size": n}
    report["old_pool_used"] = len(old_pool)
    (HERE / f"PLAN_018{args.prefix}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
