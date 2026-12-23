"""093 B: retrieval verification on the ten public inputs and synthetic cases.

7000 is the delivered configuration (one global heap). 7000c is the same source
built with RANK93_CHUNK=5000, used only to measure what chunking costs.
Nothing here is a board measurement.
"""
import ctypes as c, hashlib, json, random, re, threading
from pathlib import Path
HERE = Path(__file__).resolve().parent
B = HERE.parent
D0 = B.parents[1]
LOG = B / "work/logits"
CTL = D0 / "092/control"
W = 1025
TAGS = ("7000", "5000p", "5000f", "7000c")

def sha(x):
    return hashlib.sha256(x).hexdigest()

class Lib:
    def __init__(self, tag):
        self.tag = tag
        self.lib = c.CDLL(str(B / "build" / tag / "rank93.dll"))
        f4 = [c.c_void_p, c.c_int, c.POINTER(c.c_int), c.POINTER(c.c_int)]
        self.lib.rank91.argtypes = f4
        self.lib.exhaustive91.argtypes = f4
        self.lib.tighter91.argtypes = f4
        self.lib.rank93_apply.argtypes = f4 + [c.c_void_p, c.c_int]
        self.lib.rank93_probe.argtypes = [c.POINTER(c.c_int)]
        self.lib.shim_cancel.argtypes = [c.c_int]
        self.lib.shim_polls.restype = c.c_int
        self.lib.rank91bytes.restype = c.c_int
        self.lib.rank93rows.restype = c.c_int
        self.lib.rank93chunk.restype = c.c_int

    def probe(self):
        o = (c.c_int * 16)()
        assert self.lib.rank93_probe(o) == 0
        keys = ("sizeof", "alignof", "off_bound", "off_idx", "off_visits", "rows",
                "chunk", "max_len", "sizeof_ends", "score83_bytes", "sizeof_bound",
                "sizeof_idx", "off_spans")
        return dict(zip(keys, list(o[:13])))

    def call(self, fn, z, n):
        ids, sc = (c.c_int * 3)(), (c.c_int * 3)()
        rc = fn(z, n, ids, sc)
        return rc, list(ids), list(sc)

    def run(self, z, n, mode="rank"):
        fn = {"rank": self.lib.rank91, "exhaustive": self.lib.exhaustive91,
              "tighter": self.lib.tighter91}[mode]
        return self.call(fn, z, n)


def buf(vals):
    return (c.c_float * len(vals))(*vals)


def load_dev(i):
    data = (LOG / ("dev%d.f32" % i)).read_bytes()
    ref = json.loads((CTL / ("dev%d.json" % i)).read_text(encoding="utf-8"))
    n = ref["frames"]
    assert len(data) == n * W * 4
    arr = (c.c_float * (n * W)).from_buffer_copy(data)
    return c.cast(arr, c.c_void_p), n, ref, arr


def parse_bank(path):
    t = Path(path).read_text(encoding="ascii")
    def arr(name):
        m = re.search(r"static const uint\d+_t " + name + r"\[\]=\{(.*?)\};", t, re.S)
        return [int(x) for x in m.group(1).replace("\n", "").split(",") if x.strip()]
    return arr("starts83"), arr("labels83")


def main():
    res = dict(variants={}, dev=[], synthetic={}, anomalies={}, cancel={}, concurrency={})
    libs = {t: Lib(t) for t in TAGS}
    for t, l in libs.items():
        res["variants"][t] = l.probe()
        print(t, l.probe(), flush=True)

    # ---- ten public inputs ----
    for i in range(10):
        z, n, ref, arr = load_dev(i)
        row = dict(sample=i, frames=n,
                   logits_sha256=sha((LOG / ("dev%d.f32" % i)).read_bytes()))
        for tag in TAGS:
            rc, ids, sc = libs[tag].run(z, n, "rank")
            assert rc >= 0, (tag, i, rc)
            row[tag] = dict(ids=ids, scores=sc, visits=rc)
        rc0, ids0, sc0 = libs["7000"].run(z, n, "exhaustive")
        assert rc0 >= 0
        row["7000_exhaustive"] = dict(ids=ids0, scores=sc0, visits=rc0)
        rc2, ids2, sc2 = libs["7000"].run(z, n, "tighter")
        assert rc2 >= 0
        row["7000_tighter"] = dict(ids=ids2, scores=sc2, visits=rc2)
        assert ids0 == row["7000"]["ids"] == ids2 == row["7000c"]["ids"], (i, ids0, row["7000"]["ids"])
        dev = max(abs(a - b) for a, b in zip(sc0, row["7000"]["scores"]))
        assert dev == 0, (i, dev)
        assert row["5000f"]["ids"] == ref["rank91"]["ids"]
        assert row["5000f"]["scores"] == ref["rank91"]["scores"]
        row["max_abs_score_dev_vs_exhaustive"] = dev
        row["top3_changed_vs_5000"] = row["7000"]["ids"] != row["5000f"]["ids"]
        res["dev"].append(row)
        print("dev", i, n, "7000", row["7000"]["ids"], "5000f", row["5000f"]["ids"],
              "visits", row["7000"]["visits"], "chunked", row["7000c"]["visits"],
              "exhaustive", rc0, flush=True)

    # ---- reproducible random logits ----
    rng = random.Random(93093)
    rand = []
    for n in (1, 2, 5, 7, 8, 15, 20, 30, 47, 62, 76, 120, 152):
        vals = [rng.uniform(-10, 9) for _ in range(n * W)]
        z = c.cast(buf(vals), c.c_void_p)
        a = libs["7000"].run(z, n, "rank")
        b = libs["7000"].run(z, n, "exhaustive")
        g = libs["7000c"].run(z, n, "rank")
        assert a[0] >= 0 and b[0] >= 0 and g[0] >= 0, (n, a[0], b[0], g[0])
        assert a[1] == b[1] == g[1], (n, a[1], b[1], g[1])
        assert a[2] == b[2] == g[2], (n, a[2], b[2], g[2])
        rand.append(dict(frames=n, ids=a[1], scores=a[2], visits_rank=a[0],
                        visits_exhaustive=b[0], visits_chunked=g[0],
                        logits_sha256=sha(bytes(buf(vals)))))
    res["synthetic"]["random"] = rand
    print("random ok", [r["frames"] for r in rand], flush=True)

    # ---- equal scores: uniform logits force exact ties ----
    ties = []
    for n in (15, 30, 49):
        vals = [0.0] * (n * W)
        z = c.cast(buf(vals), c.c_void_p)
        a = libs["7000"].run(z, n, "rank")
        b = libs["7000"].run(z, n, "exhaustive")
        g = libs["7000c"].run(z, n, "rank")
        assert a[1] == b[1] == g[1] and a[2] == b[2] == g[2], (n, a, b, g)
        if len(set(a[2])) == 1:
            assert a[1] == sorted(a[1]) and len(set(a[1])) == 3, (n, a)
        ties.append(dict(frames=n, ids=a[1], scores=a[2],
                        equal_top_scores=len(set(a[2])) == 1))
    res["synthetic"]["equal_scores"] = ties
    print("ties ok", ties, flush=True)

    # ---- repeated tokens inside one question ----
    starts, labels = parse_bank(B / "work/bank7000.h")
    dup = [k for k in range(len(starts) - 1)
           if any(labels[j] == labels[j - 1] for j in range(starts[k] + 1, starts[k + 1]))]
    assert dup, "bank has no adjacent duplicate token row"
    target = max(dup, key=lambda k: starts[k + 1] - starts[k])
    toks = labels[starts[target]:starts[target + 1]]
    n = 40
    vals = [0.0] * (n * W)
    for t in range(n):
        for tk in toks:
            vals[t * W + tk] = 10.0
    z = c.cast(buf(vals), c.c_void_p)
    a = libs["7000"].run(z, n, "rank")
    b = libs["7000"].run(z, n, "exhaustive")
    g = libs["7000c"].run(z, n, "rank")
    assert a[1] == b[1] == g[1] and a[2] == b[2] == g[2]
    assert a[1][0] == target + 1, (target, a[1])
    res["synthetic"]["repeated_tokens"] = dict(rows_with_adjacent_duplicate=len(dup),
        target_id=target + 1, target_len=len(toks), ids=a[1], scores=a[2],
        visits_rank=a[0], visits_exhaustive=b[0], visits_chunked=g[0])
    print("repeated tokens ok, rows with adjacent duplicate:", len(dup),
          "target", target + 1, flush=True)

    # ---- short frames ----
    short = []
    rng = random.Random(1093)
    for n in (1, 2, 3, 5):
        vals = [rng.uniform(-10, 9) for _ in range(n * W)]
        z = c.cast(buf(vals), c.c_void_p)
        a = libs["7000"].run(z, n, "rank")
        b = libs["7000"].run(z, n, "exhaustive")
        assert a[0] >= 0 and b[0] >= 0 and a[1] == b[1] and a[2] == b[2], (n, a, b)
        short.append(dict(frames=n, ids=a[1], scores=a[2],
                          nonzero=sum(1 for x in a[1] if x)))
    res["synthetic"]["short_frames"] = short
    print("short ok", short, flush=True)

    # ---- anomalies ----
    z0, n0, _, _ = load_dev(0)
    an = {}
    an["frames_0"] = libs["7000"].run(z0, 0, "rank")[0]
    an["frames_153"] = libs["7000"].run(z0, 153, "rank")[0]
    an["null_logits"] = libs["7000"].call(libs["7000"].lib.rank91, None, 15)[0]
    an["null_ids"] = libs["7000"].lib.rank91(z0, 15, None, (c.c_int * 3)())
    nan = buf([0.0] * W); nan[0] = float("nan")
    an["nan"] = libs["7000"].run(c.cast(nan, c.c_void_p), 1, "rank")[0]
    inf = buf([0.0] * W); inf[5] = float("inf")
    an["inf"] = libs["7000"].run(c.cast(inf, c.c_void_p), 1, "rank")[0]
    big = buf([0.0] * W); big[7] = 1e13
    an["too_large"] = libs["7000"].run(c.cast(big, c.c_void_p), 1, "rank")[0]
    for k, v in an.items():
        assert v < 0, (k, v)
    res["anomalies"] = an
    print("anomalies", an, flush=True)

    # ---- alignment and caller supplied scratch ----
    l = libs["7000"]
    size = l.lib.rank91bytes()
    raw = (c.c_char * (size + 64))()
    base = c.addressof(raw)
    al = {}
    ids, sc = (c.c_int * 3)(), (c.c_int * 3)()
    for off in (0, 1, 2, 3, 4, 8):
        p = c.c_void_p(base + off)
        al["offset_%d" % off] = l.lib.rank93_apply(z0, n0, ids, sc, p, 1)
    assert al["offset_0"] >= 0 and al["offset_4"] >= 0 and al["offset_8"] >= 0, al
    assert al["offset_1"] == al["offset_2"] == al["offset_3"] == -1, al
    assert al["offset_0"] == al["offset_4"] == al["offset_8"], al
    res["anomalies"]["alignment"] = al
    print("alignment", al, flush=True)

    # ---- cancel then restart ----
    l.lib.shim_cancel(0)
    rc, ref_ids, ref_sc = l.run(z0, n0, "rank")
    assert rc >= 0
    total = l.lib.shim_polls()
    points = sorted({1, 2, 3, 5, 10, total // 2, max(1, total - 1), total})
    can = []
    for at in points:
        l.lib.shim_cancel(at)
        r1 = l.run(z0, n0, "rank")
        l.lib.shim_cancel(0)
        r2 = l.run(z0, n0, "rank")
        assert r1[0] == -3, (at, r1[0])
        assert r2[0] == rc and r2[1] == ref_ids and r2[2] == ref_sc, (at, r2)
        can.append(dict(cancel_at=at, cancelled_rc=r1[0], restart_rc=r2[0],
                        restart_matches=bool(r2[1] == ref_ids and r2[2] == ref_sc)))
    res["cancel"] = dict(total_polls=total, points=can)
    print("cancel ok, polls", total, points, flush=True)

    # ---- concurrency ----
    l.lib.shim_cancel(0)
    out = []
    lock = threading.Lock()
    def worker():
        r = l.run(z0, n0, "rank")
        with lock:
            out.append(r)
    ts = [threading.Thread(target=worker) for _ in range(4)]
    for t in ts: t.start()
    for t in ts: t.join()
    assert len(out) == 4 and all(r[0] == rc and r[1] == ref_ids and r[2] == ref_sc for r in out)
    res["concurrency"] = dict(threads=4, workspace_bytes=size,
                             peak_concurrent_bytes=4 * size, all_identical=True)
    print("concurrency ok", res["concurrency"], flush=True)

    (B / "work/results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print("PASS retrieval verification")


if __name__ == "__main__":
    main()