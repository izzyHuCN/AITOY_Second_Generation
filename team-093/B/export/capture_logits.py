"""093 B: run the ten public dev inputs through the real 092 encoder and store logits."""
import ctypes as c, hashlib, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
B = HERE.parent
D0 = B.parents[1]
ROOT = D0.parents[3]
CTL = D0 / "092/control"
OUT = B / "work/logits"
OUT.mkdir(parents=True, exist_ok=True)

def sha(x):
    return hashlib.sha256(x).hexdigest()

class Item(c.Structure):
    _fields_ = [("i", c.c_int), ("v", c.c_float)]

class Out(c.Structure):
    _fields_ = [("lm", c.c_char * 4096), ("raw", c.c_char * 4096), ("nf", c.c_int),
                ("k", c.c_int), ("best", Item * 3), ("t", c.c_int64), ("r", c.c_int64)]

lib = c.CDLL(str(B / "build/capture/capture.dll"))
x = (ROOT / "source-led/upstream/oido_v2a.tnm").read_bytes()
y = (ROOT / "source-led/upstream/oido_v2.tlm").read_bytes()
assert len(x) == 7705504 and sha(x) == "401db1f5e7789cef76c2953c108778539eb668aef9524e82bff7ea3e265c07ef"
assert len(y) == 1288852 and sha(y) == "8329a4c94992653f6d1592be1d7747f2d3009473767d0d25c81c17a72af91283"
pad = lambda im: im.ljust((len(im) + 4095) // 4096 * 4096, b"\xff")
xm, ym = pad(x), pad(y)
lib.host84.argtypes = [c.c_char_p] * 3 + [c.c_int, c.POINTER(Out)] + 5 * [c.c_int]
lib.step88.argtypes = [c.c_int]
lib.inspect91.argtypes = [c.POINTER(c.c_int)]
lib.last93.restype = c.POINTER(c.c_float)
lib.last93frames.restype = c.c_int

allowed = json.loads((CTL / "allowed.json").read_text(encoding="utf-8"))
assert len(allowed) == 10
summary = []
try:
    for i in range(10):
        ref = json.loads((CTL / ("dev%d.json" % i)).read_text(encoding="utf-8"))
        raw = (CTL / ("dev%d.bin" % i)).read_bytes()
        assert sha(raw) == ref["sha256"] == allowed[i], i
        buf = (bytes(12800) + raw).ljust(192000, b"\0")
        pcm = buf[2 * ref["a"]:2 * ref["b"]]
        out = Out()
        lib.step88(320)
        rc = lib.host84(xm, ym, pcm, len(pcm) // 2, c.byref(out), 0, 0, 0, 0, 0)
        assert rc == 0, (i, rc)
        nf = lib.last93frames()
        assert nf == out.nf == ref["frames"], (i, nf, out.nf, ref["frames"])
        assert out.lm.decode() == ref["lm"] and out.raw.decode() == ref["greedy"], i
        data = c.string_at(lib.last93(), nf * 1025 * 4)
        (OUT / ("dev%d.f32" % i)).write_bytes(data)
        q = (c.c_int * 12)()
        lib.inspect91(q)
        ids, scores = list(q[0:6:2]), list(q[1:6:2])
        assert ids == ref["rank91"]["ids"] and scores == ref["rank91"]["scores"], (i, ids, scores, ref["rank91"])
        summary.append(dict(sample=i, frames=nf, lm=out.lm.decode(), greedy=out.raw.decode(),
                           engine_rank91_ids=ids, engine_rank91_scores=scores,
                           logits_sha256=sha(data), bytes=len(data)))
        print(i, nf, ids, scores, flush=True)
finally:
    lib.finish84()
(B / "work/logits/summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print("PASS ten public inputs captured")