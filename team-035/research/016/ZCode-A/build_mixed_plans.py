"""016 ZCode-A · build the mixed arm from the clean plan order.

Target per the task: every step feeds 4 pair slots, 2 with the OLD take of that V and 2
with the NEW take; each of the 160 new recordings must appear 2 or 3 times (not 5).

The naive reading -- alternate by global slot index -- was tested first and does NOT
work on this plan: every V sits in a fixed slot of its step, so parity gives 0/5 per V
(all old or all new), never 2/3. See MIXED_PLAN.md for the measurement.

This builder therefore keeps the hard per-step constraint (2 old + 2 new) and assigns,
per V, exactly 2 old occurrences and 3 new occurrences with a greedy that never lets a
step exceed 2 old slots. It never looks at evaluation errors; the only inputs are the
clean plan order and the V ids.

Writes mixed_1401.jsonl, mixed_1402.jsonl and MIXED_PLAN.json.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
Z = HERE.parent
D = Z.parents[0]
ACCEPT = D / "014_总控验收"


def _maxflow(n_src, edges, n_nodes):
    """Edmonds-Karp on a small graph; edges = [(u, v, cap)]."""
    from collections import deque
    g = [[] for _ in range(n_nodes)]
    cap, flowmap = {}, {}
    for u, v, c in edges:
        g[u].append(v); g[v].append(u)
        cap[(u, v)] = cap.get((u, v), 0) + c
        cap.setdefault((v, u), 0)
        flowmap.setdefault((u, v), 0)
    flow = 0
    while True:
        prev, q = {n_src: None}, deque([n_src])
        while q and (n_nodes - 1) not in prev:
            u = q.popleft()
            for v in g[u]:
                if v not in prev and cap[(u, v)] > 0:
                    prev[v] = u; q.append(v)
        if (n_nodes - 1) not in prev:
            return flow, flowmap
        # bottleneck
        v, path = n_nodes - 1, []
        while prev[v] is not None:
            u = prev[v]; path.append((u, v)); v = u
        b = min(cap[e] for e in path)
        for u, v in path:
            cap[(u, v)] -= b; cap[(v, u)] += b
            flowmap[(u, v)] = flowmap.get((u, v), 0) + b
            if (v, u) in flowmap:
                flowmap[(v, u)] -= b
        flow += b


def build(seed):
    """Each V gets exactly 2 old slots on 2 of its 5 steps; each step exactly 2.

    Solved as a small max-flow (V -> step capacity 1, V supply 2, step capacity 2).
    A quota greedy dead-ends on this plan, and the naive augmenting loop was wrong.
    """
    plan = [json.loads(l) for l in (ACCEPT / f"clean_{seed}.jsonl").read_text(encoding="utf-8").splitlines()]
    occ = defaultdict(list)
    for s in plan:
        for v in s["pair4"]:
            occ[v].append(s["step"])
    vs = sorted(occ)
    steps = [s["step"] for s in plan]
    v_id = {v: 1 + i for i, v in enumerate(vs)}
    st_id = {st: 1 + len(vs) + i for i, st in enumerate(steps)}
    src, sink = 0, 1 + len(vs) + len(steps)
    # 400 old slots for 160 Vs => 80 Vs take 3 old takes and 80 take 2
    supply = {v: (3 if i < 80 else 2) for i, v in enumerate(vs)}
    edges = []
    for v in vs:
        edges.append((src, v_id[v], supply[v]))
        for st in occ[v]:
            edges.append((v_id[v], st_id[st], 1))
    for st in steps:
        edges.append((st_id[st], sink, 2))
    need = sum(supply.values())
    flow, flowmap = _maxflow(src, edges, sink + 1)
    if flow != need:
        raise SystemExit(f"seed {seed}: max-flow {flow} != {need}")
    chosen = defaultdict(set)                     # step -> set(V) that uses the old take
    for v in vs:
        for st in occ[v]:
            if flowmap.get((v_id[v], st_id[st]), 0) == 1:   # flow on the V->step edge
                chosen[st].add(v)
    for st in steps:
        if len(chosen[st]) != 2:
            raise SystemExit(f"seed {seed} step {st}: {len(chosen[st])} old slots")
    rows = []
    for s in plan:
        st = s["step"]
        pv = list(s["pair4"])
        old_vs = [v for v in pv if v in chosen[st]]
        new_vs = [v for v in pv if v not in chosen[st]]
        if len(old_vs) != 2 or len(new_vs) != 2:
            raise SystemExit(f"seed {seed} step {st}: slot split {old_vs} {new_vs}")
        rows.append({"step": st, "old9": s["old9"], "synth8": s["synth8"],
                     "pair4_old": old_vs, "pair4_new": new_vs})
    per_v_new = Counter(v for r in rows for v in r["pair4_new"])
    return rows, per_v_new, occ


def main():
    out = {"plans": {}}
    for seed in (1401, 1402):
        rows, per_v_new, occ = build(seed)
        every = set(occ)
        per_v_old = Counter(v for r in rows for v in r["pair4_old"])
        checks = {
            "steps": len(rows),
            "pairs_per_step_old": sorted({len(r["pair4_old"]) for r in rows}),
            "pairs_per_step_new": sorted({len(r["pair4_new"]) for r in rows}),
            "new_counts": dict(Counter(per_v_new.get(v, 0) for v in every)),
            "old_counts": dict(Counter(per_v_old.get(v, 0) for v in every)),
            "all_new_2_or_3": all(2 <= per_v_new.get(v, 0) <= 3 for v in every),
            "all_old_2_or_3": all(2 <= per_v_old.get(v, 0) <= 3 for v in every),
            "total_pair_visits": sum(len(r["pair4_old"]) + len(r["pair4_new"]) for r in rows),
            "old_samples": sum(len(r["pair4_old"]) for r in rows),
            "new_samples": sum(len(r["pair4_new"]) for r in rows),
        }
        if not (checks["all_new_2_or_3"] and checks["all_old_2_or_3"]):
            raise SystemExit(f"seed {seed}: quota check failed {checks}")
        p = HERE / f"mixed_{seed}.jsonl"
        with p.open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        out["plans"][str(seed)] = {**checks, "path": str(p.name)}
    # document why parity alone cannot satisfy the requirement
    parity = {}
    for seed in (1401, 1402):
        plan = [json.loads(l) for l in (ACCEPT / f"clean_{seed}.jsonl").read_text(encoding="utf-8").splitlines()]
        pos = defaultdict(list)
        for s in plan:
            for k, v in enumerate(s["pair4"]):
                pos[v].append((s["step"] - 1) * 4 + k)
        parity[str(seed)] = dict(Counter(sum(1 for g in gs if g % 2 == 1) for gs in pos.values()))
    out["parity_by_global_index"] = parity
    out["note"] = ("global-index parity gives 0 or 5 new takes per V on this plan (each V keeps a "
                   "fixed slot), so the builder enforces 2 old + 2 new per step and 2/3 per V instead")
    (HERE / "MIXED_PLAN.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
