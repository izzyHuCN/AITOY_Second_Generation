"""093-A boundary check on real speech (fixture 8): encoder chunk boundaries at
15/16/17, 31/32/33 and 47/48/49 frames.

For every boundary the same audio is run three ways and must agree:
  ref     092 original full-input path (mode 0, exhaustive ranking)
  span    streaming path fed with prefixes that end exactly on the sample count
          that completes encoder chunk j (20480*j + 20520 from stream start)
  front   streaming path fed with the capture front end's own events, baseline
          and early-commit emulation
Host only; no board timing is claimed here.
"""
import ctypes as c, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[0]))
from a93 import *            # noqa: F401,F403  lib, front, run, fixture, BUILD
from a93_tests import trace  # noqa: F401

BOUNDS = (15, 16, 17, 31, 32, 33, 47, 48, 49)
LEAD = 6400                  # samples of silence in front of the speech, as in the fixtures


def need(j):
    """samples from stream start that complete encoder chunk j"""
    return 20480 * j + 20520


def seq_for(a, L):
    seq, j = [], 0
    while need(j) < L:
        seq += [a, a + need(j), 0]
        j += 1
    seq += [a, a + L, 1]
    return seq


def main():
    raw, meta, buf, a0, b0, last, n = fixture(8)
    pcm_full = buf[2 * a0:2 * b0]
    out = {}
    for nf in BOUNDS:
        L = (nf - 1) * 1280
        pcm = pcm_full[:2 * L]
        lib.choose92(0)
        lib.inject92(2)
        ref = run(pcm, mode=0, step=0)
        lib.inject92(0)
        assert ref[0]["frames"] == nf, (nf, ref[0]["frames"])

        a = LEAD
        buf2 = (bytes(2 * a) + pcm).ljust(192000, b"\0")
        seq = seq_for(a, L)
        span = {}
        for choose in (0, 1):
            lib.choose92(choose)
            got = run(buf2, seq)
            assert got[0] == ref[0], (nf, choose, got[0], ref[0])
            assert got[1] == ref[1], (nf, choose, got[1], ref[1])
            assert got[2]["fallback"] == 0, (nf, choose)
            head, blocks = trace()
            span[choose] = dict(blocks=head["blocks"], spans=head["spans"], resets=head["resets"],
                                chunks=[[b["index"], b["rows"], b["kind"], b["reason"]] for b in blocks],
                                reuse=got[2]["reuse"], discard=got[2]["discard"])

        front_rows = {}
        for early in (0, 1):
            e = (c.c_int * 906)()
            tm = (c.c_int * 302)()
            dg = (c.c_int * 6)()
            cnt = front.sequenceFront93(buf2, 96000, 1, early, 1, e, tm, dg)
            assert cnt > 0, (nf, early, cnt)
            s = list(e[:3 * cnt])
            assert s[-1] == 1, (nf, early, s[-3:])
            fa, fb = s[-3], s[-2]
            assert 0 <= fa < fb <= 96000, (nf, early, fa, fb)
            # the front end keeps its own tail pad, so its crop may be longer than L;
            # the exact frame boundary is pinned by the span path above.
            lib.choose92(1)
            got = run(buf2, s)
            lib.inject92(2)
            ref2 = run(buf2[2 * fa:2 * fb], mode=0, step=0)
            lib.inject92(0)
            assert got[0] == ref2[0], (nf, early, got[0], ref2[0])
            assert got[1] == ref2[1], (nf, early)
            assert got[2]["fallback"] == 0, (nf, early)
            front_rows[early] = dict(events=cnt, crop=[fa, fb], frames=ref2[0]["frames"],
                                     early_commits=dg[3], trial=dg[5], trial_rejected=dg[4])

        out[nf] = dict(frames=nf, samples=L, prefix_spans=len(seq) // 3 - 1,
                       greedy=ref[0]["greedy"], lm=ref[0]["lm"],
                       ids=ref[1]["ids"], scores=ref[1]["scores"],
                       span_path=span, front_path=front_rows, identical=True)
        print(nf, "frames", ref[0]["frames"], "prefix", len(seq) // 3 - 1,
              "chunks", span[1]["chunks"], "front", {k: (v["frames"], v["early_commits"]) for k, v in front_rows.items()},
              flush=True)

    # state release: the full fixture still reproduces the 092 truth afterwards
    lib.choose92(0)
    lib.inject92(2)
    truth = run(pcm_full, mode=0, step=0)
    lib.inject92(0)
    assert all(truth[0][k] == meta[k] for k in ("frames", "greedy", "lm"))
    assert all(truth[1][k] == meta["rank91"][k] for k in ("ids", "scores"))
    assert truth[2]["visits"] == 5000

    payload = dict(sample=8, crop=[a0, b0], bounds=out, state_released=True,
                   note="host only; frames are encoder rows of the final crop")
    (BUILD / "bounds_real.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf8")
    print("PASS real-speech boundaries", len(out))


if __name__ == "__main__":
    try:
        main()
    finally:
        lib.finish84()
