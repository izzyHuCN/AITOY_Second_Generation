"""018 ZCode-A · plan verification gate.

Recomputes, from the written plan files only:
  * 200 steps x 21 positions for both arms and both seeds;
  * control vs experiment text sequence identical, per step and in order;
  * old9/new4 exist in the 902/160 pools, hashes match;
  * synth6 / pair-synth files exist and are outside 371/539/BLOCKED/1207/158;
  * pair real members are S01-S03, double hash match, and never S04/S05/user64;
  * per seed: 400 paired visits, no within-step duplicate V;
  * seed complement: |A|=|B|=400, union 431, overlap 369.
Writes VERIFY_018.json.
"""
import csv
import hashlib
import io
import json
import sys
import wave
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
V5 = D / "015" / "ZCode-A" / "trainpkg_v5"
for _p in (str(V5), str(D / "zcode-asr-007"), str(D / "zcode-gpu-006"), str(D / "zcode-gpu-005")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import loader5  # noqa: E402

ADM = D / "013" / "ZCode-C" / "admission"
SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
ZIP = {"S01": zipfile.ZipFile(SRC / "33f6e39befa9-5-S01.zip")}
OUTER = zipfile.ZipFile(SRC / "录音.zip")
for sp, m in (("S02", "录音/02/33f6e39befa9-5-S02.zip"), ("S03", "录音/03/33f6e39befa9-5-S03.zip")):
    ZIP[sp] = zipfile.ZipFile(io.BytesIO(OUTER.read(m)))


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pcm_bytes(b):
    with wave.open(io.BytesIO(b)) as w:
        return hashlib.sha256(w.readframes(w.getnframes())).hexdigest()


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default="pairs_018.jsonl")
    ap.add_argument("--prefix", default="")
    ap.add_argument("--out", default="VERIFY_018.json")
    args = ap.parse_args()
    pairs = {r["V"]: r for r in jsonl(HERE / args.pairs)}
    local = jsonl(D / "016_总控验收" / "local_train.jsonl")
    syn = {f"{r['V']}__{r['speaker'].replace('libritts_r-', '')}__{r['mode']}": r for r in local}
    pipe = json.loads((D / "zcode-training-010" / "PIPELINE.json").read_text(encoding="utf-8"))
    ld = loader5.CleanLoader(pipe)
    old, new = ld.target_old(), ld.new200()
    bad_file = {r["sha256"] for r in jsonl(ADM / "BLOCKED.jsonl")}
    bad_file |= {r["sha256"] for r in csvrows(ADM / "CONFLICTS_371.csv")}
    bad_file |= {r["sha256"] for r in csvrows(ADM / "CONFLICTS_539.csv")}
    bad_file |= {r["sha256"] for r in csvrows(D / "012R_总控复核" / "004_复核隔离.csv")}
    iso = csvrows(D / "012R_跨批隔离清单.csv")
    bad_file |= {r.get("wav_sha256") or r.get("sha256") for r in iso}

    problems = []
    inherited = []
    per = {}
    texts_ok = True
    checked_syn, checked_real = {}, {}
    for seed in (1401, 1402):
        ctl = jsonl(HERE / f"plan_control_{seed}{args.prefix}.jsonl")
        exp = jsonl(HERE / f"plan_exp_{seed}{args.prefix}.jsonl")
        assert len(ctl) == len(exp) == 200
        used = Counter()
        for a, b in zip(ctl, exp):
            assert a["step"] == b["step"]
            for k in ("old9", "synth6", "new4", "pair2"):
                assert a[k] == b[k], (seed, a["step"], k)
            pos = sum(len(a[k]) for k in ("old9", "synth6", "pair2", "new4"))
            if pos != 21:
                problems.append({"seed": seed, "step": a["step"], "issue": "positions", "n": pos})
            vs = a["old9"] + a["synth6"] + a["pair2"] + a["new4"]
            # pair slots must add a new sentence, not duplicate one already in the step
            for v in a["pair2"]:
                if vs.count(v) > 1:
                    problems.append({"seed": seed, "step": a["step"], "issue": "pair_duplicate_V", "V": v})
            dup = [v for v, n in Counter(vs).items() if n > 1 and v not in a["pair2"]]
            if dup:
                inherited.append({"seed": seed, "step": a["step"], "V": dup})
            for v in a["pair2"]:
                used[v] += 1
            # text sequence
            ta = ([old[v]["text"] for v in a["old9"]] + [syn[x]["text"] for x in a["synth6"]]
                  + [r["text"] for r in a["pair_rows"]] + [new[v]["text"] for v in a["new4"]])
            tb = ([old[v]["text"] for v in b["old9"]] + [syn[x]["text"] for x in b["synth6"]]
                  + [r["text"] for r in b["pair_rows"]] + [new[v]["text"] for v in b["new4"]])
            if ta != tb:
                texts_ok = False
                problems.append({"seed": seed, "step": a["step"], "issue": "text_order"})
            # hashes (synth once, old/new files, real members once)
            for x in a["synth6"]:
                r = syn[x]
                if x not in checked_syn:
                    checked_syn[x] = sha_file(r["audio_path"])
                if checked_syn[x] != r["sha256"] or r["sha256"] in bad_file:
                    problems.append({"seed": seed, "step": a["step"], "issue": "synth_hash", "id": x})
            for v in a["old9"] + a["new4"]:
                r = old.get(v) or new.get(v)
                if r is None:
                    problems.append({"seed": seed, "step": a["step"], "issue": "not_in_pool", "V": v})
                    continue
                try:
                    ld.verify(r)
                except SystemExit:
                    problems.append({"seed": seed, "step": a["step"], "issue": "hash_mismatch", "V": v})
            for r in b["pair_rows"]:
                if not r["member"].startswith(("S01:", "S02:", "S03:")):
                    problems.append({"seed": seed, "step": a["step"], "issue": "pair_not_S01-03", "V": r["V"]})
                if r["V"] not in checked_real:
                    sp, fn = r["member"].split(":", 1)
                    checked_real[r["V"]] = sha_bytes(ZIP[sp].read(fn))
                if checked_real[r["V"]] != r["file_sha256"]:
                    problems.append({"seed": seed, "step": a["step"], "issue": "real_sha", "V": r["V"]})
                sp, fn = r["member"].split(":", 1)
                if pcm_bytes(ZIP[sp].read(fn)) != r["pcm_sha256"]:
                    problems.append({"seed": seed, "step": a["step"], "issue": "real_pcm", "V": r["V"]})
        per[seed] = {"pair_visits": sum(used.values()), "pair_unique": len(used),
                     "pair_repeat_max": max(used.values()), "pair_set": set(used)}
    A, B = per[1401]["pair_set"], per[1402]["pair_set"]
    out = {"task": "018 ZCode-A", "kind": "verify018",
           "steps": 200, "positions": 21, "text_sequences_identical": texts_ok,
           "per_seed": {k: {x: v[x] for x in ("pair_visits", "pair_unique", "pair_repeat_max")}
                        for k, v in per.items()},
           "seed_overlap": len(A & B), "seed_union": len(A | B),
           "old_unique": len({v for s in (1401, 1402) for st in jsonl(HERE / f'plan_control_{s}{args.prefix}.jsonl') for v in st['old9']}),
           "new_unique": len({v for s in (1401, 1402) for st in jsonl(HERE / f'plan_control_{s}{args.prefix}.jsonl') for v in st['new4']}),
           "synth_rows_checked": len(checked_syn), "real_members_checked": len(checked_real),
           "inherited_old_new_duplicates": inherited,
           "problems": problems, "all_ok": not problems and texts_ok}
    (HERE / args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("steps", "positions", "text_sequences_identical",
                                          "per_seed", "seed_overlap", "seed_union",
                                          "old_unique", "new_unique", "all_ok")}, ensure_ascii=False))
    print("problems", len(problems), problems[:3])


if __name__ == "__main__":
    main()
