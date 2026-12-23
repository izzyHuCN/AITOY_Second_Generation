"""093-A private host harness. Baseline reproduction of the 092 host path."""
import ctypes as c, hashlib, json, sys, time
from pathlib import Path

A = Path(__file__).resolve().parents[2]
D0 = A.parents[1]
ROOT = D0.parents[3]
P = D0 / "092/control"
BUILD = A / "work/build"

def sha(x):
    return hashlib.sha256(x).hexdigest()

def read(p):
    return json.loads(Path(p).read_bytes())

def pad(im):
    return im.ljust((len(im) + 4095) // 4096 * 4096, b"\xff")

def models():
    x = (ROOT / "source-led/upstream/oido_v2a.tnm").read_bytes()
    y = (ROOT / "source-led/upstream/oido_v2.tlm").read_bytes()
    assert len(x) == 7705504 and sha(x) == "401db1f5e7789cef76c2953c108778539eb668aef9524e82bff7ea3e265c07ef"
    assert len(y) == 1288852 and sha(y) == "8329a4c94992653f6d1592be1d7747f2d3009473767d0d25c81c17a72af91283"
    return pad(x), pad(y)

class Item(c.Structure):
    _fields_ = [("i", c.c_int), ("v", c.c_float)]

class Out(c.Structure):
    _fields_ = [("lm", c.c_char * 4096), ("raw", c.c_char * 4096), ("nf", c.c_int), ("k", c.c_int),
                ("best", Item * 3), ("t", c.c_int64), ("r", c.c_int64)]

lib = c.CDLL(str(BUILD / "host83.dll"))
front = c.CDLL(str(BUILD / "front90.dll"))
X, Y = models()
lib.host84.argtypes = [c.c_char_p] * 3 + [c.c_int, c.POINTER(Out)] + 5 * [c.c_int]

def test(pcm, mode, step=320, cancel=0):
    out = Out()
    lib.step88(step)
    rc = lib.host84(X, Y, pcm, len(pcm) // 2, c.byref(out), mode, 0, 0, 0, cancel)
    if cancel:
        assert rc == -1 and not any(bytes(out)), (cancel, rc)
        return None
    assert rc == 0, rc
    return dict(frames=out.nf, greedy=out.raw.decode(), lm=out.lm.decode())

def run(buf, sequence=(), cancel=0, mode=2, step=320):
    assert not lib.sequence91((c.c_int * len(sequence))(*sequence), len(sequence) // 3)
    result = test(buf, mode, step, cancel)
    q = (c.c_int * 12)()
    if cancel:
        lib.inspect91(q)
        assert not any(q[:6])
        return None
    assert lib.inspect91(q) == q[7]
    return (result, dict(ids=list(q[:6:2]), scores=list(q[1:6:2]), bytes=q[6]),
            dict(discard=q[7], reuse=q[8], applied=q[9], visits=q[10], fallback=q[11]))

def fixture(i):
    raw = (P / f"dev{i}.bin").read_bytes()
    meta = read(P / f"dev{i}.json")
    assert sha(raw) == meta["sha256"] == read(P / "allowed.json")[i]
    buf = (bytes(12800) + raw).ljust(192000, b"\0")
    q = (c.c_int * 4)()
    assert front.front90(buf, 96000, q)
    a, b, last, n = q
    assert 0 <= a < b <= n <= 96000
    return raw, meta, buf, a, b, last, n

def events(buf, enabled=1):
    ev = (c.c_int * 906)()
    diag = (c.c_int * 3)()
    count = front.sequenceFront91(buf, 96000, enabled, ev, diag)
    assert 0 < count <= 301
    return list(ev[:3 * count]), list(diag), count

def main():
    rows = []
    for i in range(10):
        raw, meta, buf, a, b, last, n = fixture(i)
        pcm = buf[2 * a:2 * b]
        lib.choose92(0)
        lib.inject92(2)
        t0 = time.perf_counter()
        truth = run(pcm, mode=0, step=0)
        lib.inject92(0)
        t_truth = time.perf_counter() - t0
        assert truth[2]["visits"] == 5000
        assert all(truth[0][k] == meta[k] for k in ("frames", "greedy", "lm")), i
        assert (meta["a"], meta["b"], meta["last_ms"], meta["n"]) == (a, b, last, n)
        assert all(truth[1][k] == meta["rank91"][k] for k in ("ids", "scores")), i
        assert truth[1]["bytes"] == 61716
        seq, diag, count = events(buf, 1)
        assert tuple(seq[-3:]) == (a, b, 1)
        assert diag[0] == last and diag[1] == n
        arms = []
        for enabled in (0, 1):
            lib.choose92(enabled)
            t0 = time.perf_counter()
            got = run(buf, seq)
            dt = time.perf_counter() - t0
            assert got[:2] == truth[:2], (i, enabled)
            assert got[2]["applied"] == (enabled and meta["frames"] >= 24) and not got[2]["fallback"]
            arms.append(dict(mode=enabled, visits=got[2]["visits"], reuse=got[2]["reuse"],
                             discard=got[2]["discard"], seconds=round(dt, 3)))
        rows.append(dict(sample=i, frames=meta["frames"], crop=[a, b], last_ms=last, n=n,
                         events=count, retries=diag[2], truth_s=round(t_truth, 3), arms=arms,
                         ids=truth[1]["ids"], scores=truth[1]["scores"]))
        print(i, meta["frames"], a, b, last, arms, flush=True)
    (BUILD / "base_check.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    print("PASS baseline ten fixtures")

if __name__ == "__main__":
    try:
        main()
    finally:
        lib.finish84()
