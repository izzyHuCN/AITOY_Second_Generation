"""093-A verification: baseline vs early-commit span policy, per-chunk trace,
boundary and negative cases. Host results only; no board timing is claimed."""
import ctypes as c, csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from a93 import *  # noqa: F401,F403

lib.t93_switch.argtypes = [c.c_int, c.c_int]
lib.t93_head.argtypes = [c.POINTER(c.c_int64), c.c_int]
lib.t93_dump.argtypes = [c.c_int, c.POINTER(c.c_int64), c.c_int]
FIELDS = ["index", "rows", "span_a", "span_b", "kind", "reason", "ready_us", "submit_us",
          "wait_us", "xfer_us", "front_us", "enc_us", "dec_us", "sync_us", "done_us", "avail_us"]
HEADF = ["blocks", "spans", "early_commits", "wakeups", "resets", "epoch_us", "capture_us",
         "early", "wake", "cur_a", "cur_b", "cur_kind", "acc_wait_us", "acc_front_us",
         "disc_blocks", "disc_us"]

def trace():
    head = (c.c_int64 * 16)()
    assert lib.t93_head(head, 16)
    blocks = []
    for i in range(int(head[0])):
        row = (c.c_int64 * 16)()
        assert lib.t93_dump(i, row, 16)
        blocks.append(dict(zip(FIELDS, [int(v) for v in row])))
    return dict(zip(HEADF, [int(v) for v in head])), blocks

def events93(buf, enabled=1, early=0, tail=0):
    ev = (c.c_int * 906)()
    tm = (c.c_int * 302)()
    diag = (c.c_int * 6)()
    count = front.sequenceFront93(buf, 96000, enabled, early, tail, ev, tm, diag)
    assert count > 0, count
    seq = list(ev[:3 * count])
    times = list(tm[:count])
    return seq, times, list(diag), count

def span_time(blocks, times, seq):
    """capture frame that published the span which completed each chunk"""
    out = []
    for b in blocks:
        hit = None
        for k in range(len(times)):
            if seq[3 * k] == b["span_a"] and seq[3 * k + 1] == b["span_b"]:
                hit = times[k]
                break
        out.append(hit)
    return out

def main():
    rows, tests = [], {}
    fixtures = []
    for i in range(10):
        raw, meta, buf, a, b, last, n = fixture(i)
        pcm = buf[2 * a:2 * b]
        lib.choose92(0)
        lib.inject92(2)
        truth = run(pcm, mode=0, step=0)
        lib.inject92(0)
        assert all(truth[0][k] == meta[k] for k in ("frames", "greedy", "lm"))
        assert all(truth[1][k] == meta["rank91"][k] for k in ("ids", "scores"))
        fixtures.append((i, meta, buf, pcm, a, b, last, n, truth))
    tests["ten_truth"] = dict(samples=len(fixtures), identical=True)
    arms = {}
    for early in (0, 1):
        lib.t93_switch(early, 0)
        arms[early] = []
        for i, meta, buf, pcm, a, b, last, n, truth in fixtures:
            seq, times, diag, count = events93(buf, 1, early, 1)
            assert tuple(seq[-3:]) == (a, b, 1)
            assert diag[0] == last and diag[1] == n
            got = run(buf, seq)
            assert got[:2] == truth[:2], (i, early)
            assert got[2]["fallback"] == 0
            head, blocks = trace()
            pub = span_time(blocks, times, seq)
            for blk, frame in zip(blocks, pub):
                rows.append(dict(sample=i, early=early, frames=meta["frames"], crop_a=a, crop_b=b,
                                 last_ms=last, events=count, early_commits=diag[3],
                                 publish_frame=frame if frame is not None else -1,
                                 publish_ms_rel=(frame * 20 - last) if frame is not None else None,
                                 **{k: blk[k] for k in FIELDS}))
            arms[early].append(dict(sample=i, frames=meta["frames"], events=count,
                                    early_commits=diag[3], trial=diag[5], trial_rejected=diag[4], head=head,
                                    chunks=[dict(index=q["index"], rows=q["rows"], kind=q["kind"],
                                                  reason=q["reason"], span=[q["span_a"], q["span_b"]],
                                                  publish_ms_rel=(f * 20 - last) if f is not None else None,
                                                  enc_us=q["enc_us"], front_us=q["front_us"],
                                                  dec_us=q["dec_us"], sync_us=q["sync_us"],
                                                  wait_us=q["wait_us"], done_us=q["done_us"]) for q, f in zip(blocks, pub)],
                                    reuse=got[2]["reuse"], discard=got[2]["discard"]))
    tests["span_policy"] = dict(early0=arms[0], early1=arms[1], identical_results=True)
    # ---- boundary frames ----
    lib.t93_switch(0, 0)
    lib.choose92(1)
    bounds = {}
    for nf in (15, 16, 17, 31, 32, 33, 47, 48, 49):
        check = run(bytes(2 * (nf - 1) * 1280))
        assert check[0]["frames"] == nf, (nf, check[0]["frames"])
        assert check[2]["applied"] == (nf >= 24)
        bounds[nf] = dict(frames=check[0]["frames"], applied=check[2]["applied"], greedy=check[0]["greedy"])
    tests["frame_boundaries"] = bounds
    lib.choose92(0)
    # ---- silence / irregular slice (short read) ----
    sil = {}
    for z in (400, 1279, 1280, 1281, 10240, 20480, 32000, 96000):
        one = run(bytes(z * 2), step=0, mode=0)[:2]
        two = run(bytes(z * 2), step=1517, mode=0)[:2]
        assert one == two, z
        sil[z] = dict(frames=one[0]["frames"], lm=one[0]["lm"])
    tests["silence_and_short_read"] = sil
    # ---- start shift, tail append, cancel, next round ----
    i, meta, buf, pcm, a, b, last, n, truth = fixtures[8]
    trial = [0, 30000, 0, 320, 31000, 0, 640, 33000, 0, 640, 30000, 0, a, b, 1]
    for early in (0, 1):
        lib.t93_switch(early, 0)
        assert run(buf, trial)[:2] == truth[:2]
    lib.t93_switch(0, 0)
    tests["start_shift"] = dict(sample=i, ok=True)
    tails = []
    for cut, off in [(400, 0), (640, 0), (1280, 0), (8000, 0), (20480, 0), (len(pcm) // 2, 320), (len(pcm) // 2, 0)]:
        lib.probe89(cut, off, 0)
        assert run(pcm)[:2] == truth[:2], (cut, off)
        tails.append([cut, off])
    tests["tail_append"] = dict(cases=tails, ok=True)
    lib.probe89(8000, 0, 1)
    out = Out()
    assert lib.host84(X, Y, pcm, len(pcm) // 2, c.byref(out), 2, 0, 0, 0, 0) == -9 and not any(bytes(out))
    lib.probe89(0, 0, 0)
    assert run(pcm)[:2] == truth[:2]
    tests["failed_tail_wiped"] = True
    count = lib.n83()
    failures = [1, 3, 12, 40, 65, 110, count // 2, count - 7, count]
    for at in failures:
        run(buf, trial, at)
        assert run(buf, trial)[:2] == truth[:2], at
    tests["cancel_then_next_round"] = dict(points=failures, ok=True)
    (BUILD / "trace.csv").write_text("", encoding="utf8")
    with (BUILD / "trace.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (BUILD / "tests.json").write_text(json.dumps(tests, indent=2, ensure_ascii=False), encoding="utf8")
    print("PASS", len(rows), "trace rows")
    for e in (0, 1):
        print("early", e, [(r["sample"], r["trial"], r["trial_rejected"], r["early_commits"],
                             [q["publish_ms_rel"] for q in r["chunks"]]) for r in arms[e]])

if __name__ == "__main__":
    try:
        main()
    finally:
        lib.finish84()
