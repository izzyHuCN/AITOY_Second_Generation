"""018 ZCode-A · paired pool.

Intersection of
  R/train_candidate.csv          the 600 colleague recordings (S01-S03)
  G / last-round usable train V  the 902 real adaptation takes used by 015-017
  016_总控验收/local_train.jsonl same-V synthetic rows (clean local pool)

A V enters the paired pool only if all three exist, its recording and file are present,
and the chosen synthetic row is outside 371 technical, 539 pending, BLOCKED, 1,207 ban
and 158 isolation lists (file and PCM domains checked separately).

Writes POOL_018.json (stats + per-V pair), UNUSED_018.json (every excluded candidate
with a reason).
"""
import csv
import hashlib
import io
import json
import sys
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
R = D / "018_录音预审"
ADM = D / "013" / "ZCode-C" / "admission"
SRC = Path("<USER_HOME>/Documents/xwechat_files/[removed]/msg/file/2026-12")
S01_ZIP = SRC / "33f6e39befa9-5-S01.zip"
OUTER = SRC / "录音.zip"
OUTER_MEMBER = {"S02": "录音/02/33f6e39befa9-5-S02.zip", "S03": "录音/03/33f6e39befa9-5-S03.zip"}

MODE_PRIORITY = {"natural": 0, "fast": 1, "slow": 2}


def jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8-sig").splitlines() if l.strip()]


def csvrows(p):
    with Path(p).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pcm_of(raw):
    with wave.open(io.BytesIO(raw)) as w:
        return hashlib.sha256(w.readframes(w.getnframes())).hexdigest()


class Packs:
    def __init__(self):
        self.z = {"S01": zipfile.ZipFile(S01_ZIP)}
        outer = zipfile.ZipFile(OUTER)
        for sp in ("S02", "S03"):
            self.z[sp] = zipfile.ZipFile(io.BytesIO(outer.read(OUTER_MEMBER[sp])))

    def rows(self, sp):
        return jsonl_bytes(self.z[sp].read("attempts.jsonl"))

    def read(self, sp, name):
        return self.z[sp].read(name)


def jsonl_bytes(b):
    return [json.loads(l) for l in b.decode("utf-8").splitlines() if l.strip()]


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--pass-file", default=None, help="Harness-A PASS.jsonl; only PASS V enter the pool")
    ap.add_argument("--pairs-out", default="pairs_018.jsonl")
    ap.add_argument("--stats-out", default="POOL_018.json")
    ap.add_argument("--unused-out", default="UNUSED_018.json")
    args = ap.parse_args()
    passed = None
    if args.pass_file:
        passed = {}
        for r in jsonl(args.pass_file):
            V = r.get("V") or r.get("id") or r.get("v_id")
            verdict = (r.get("verdict") or r.get("status") or r.get("decision") or "").upper()
            if V and verdict == "PASS":
                passed[V] = r
        if not passed:
            raise SystemExit("pass file contains no PASS rows")

    cand = csvrows(R / "train_candidate.csv")
    corpus = {r["id"]: r for r in csvrows(Path("<SG>/public-handoff-2000/corpus/recording_2000.csv"))}
    old = {r["item_id"]: r for r in jsonl(D / "zcode-training-010" / "BATCH_009_V2.jsonl")
           if r.get("role") == "adapt"}
    local = jsonl(D / "016_总控验收" / "local_train.jsonl")

    blocked = {r["sha256"] for r in jsonl(ADM / "BLOCKED.jsonl")}
    tech371 = {r["sha256"] for r in csvrows(ADM / "CONFLICTS_371.csv")}
    pend539 = {r["sha256"] for r in csvrows(ADM / "CONFLICTS_539.csv")}
    ban1207 = {r["sha256"] for r in csvrows(D / "012R_总控复核" / "004_复核隔离.csv")}
    iso = csvrows(D / "012R_跨批隔离清单.csv")
    iso_file = {r.get("wav_sha256") or r.get("sha256") for r in iso}
    iso_pcm = {r.get("pcm_sha256") for r in iso if r.get("pcm_sha256")}
    bad_file = blocked | tech371 | pend539 | ban1207 | iso_file

    by_v = defaultdict(list)
    for r in local:
        by_v[r["V"]].append(r)

    packs = Packs()
    rec_by_v = {r["id"]: r for r in cand}
    used_synth = set()
    pairs, unused = [], []

    for V in sorted(rec_by_v):
        c = rec_by_v[V]
        if passed is not None:
            p = passed.get(V)
            if not p:
                unused.append({"V": V, "speaker": c["speaker"], "reason": "not_in_harness_a_pass"})
                continue
            if p.get("pcm_sha256") and p["pcm_sha256"] != c["pcm_sha256"]:
                unused.append({"V": V, "speaker": c["speaker"], "reason": "pass_pcm_mismatch"})
                continue
        if V not in old:
            unused.append({"V": V, "speaker": c["speaker"], "reason": "not_in_last_round_train_V"})
            continue
        if V not in by_v:
            unused.append({"V": V, "speaker": c["speaker"], "reason": "no_same_V_synth"})
            continue
        # recording double-hash check (file + PCM) by whitelisted member read
        sp, fn = c["speaker"], c["file"]
        raw = packs.read(sp, fn)
        got_f, got_p = sha_bytes(raw), pcm_of(raw)
        if got_f != c["sha256"] or got_p != c["pcm_sha256"]:
            unused.append({"V": V, "speaker": sp, "reason": "recording_hash_mismatch"})
            continue
        if got_f in bad_file or got_p in iso_pcm:
            unused.append({"V": V, "speaker": sp, "reason": "recording_on_exclusion_list"})
            continue
        # choose a clean same-V synthetic row
        rows = [r for r in by_v[V] if r["sha256"] not in bad_file]
        rows.sort(key=lambda r: (MODE_PRIORITY.get(r.get("mode"), 9), r["speaker"], r["audio_path"]))
        chosen = None
        for r in rows:
            p = Path(r["audio_path"])
            if not p.exists():
                continue
            if sha_bytes(p.read_bytes()) != r["sha256"]:
                continue
            chosen = r
            break
        if chosen is None:
            unused.append({"V": V, "speaker": sp, "reason": "no_clean_same_V_synth_file"})
            continue
        text = corpus[V]["question"]
        if chosen["text"] != text:
            unused.append({"V": V, "speaker": sp, "reason": "synth_text_differs"})
            continue
        used_synth.add(chosen["sha256"])
        pairs.append({
            "V": V, "speaker": sp, "intent": c["intent"], "text": text,
            "real_member": f"{sp}:{fn}", "real_file": fn,
            "real_file_sha256": got_f, "real_pcm_sha256": got_p,
            "synth_id": f"{V}__{chosen['speaker'].replace('libritts_r-', '')}__{chosen['mode']}",
            "synth_path": chosen["audio_path"], "synth_file_sha256": chosen["sha256"],
            "synth_pcm_sha256": chosen["pcm_sha256"], "synth_mode": chosen["mode"],
            "synth_source": chosen["source"],
        })

    # per-speaker / intent balance table
    groups = Counter((p["speaker"], p["intent"]) for p in pairs)
    stats = {
        "task": "018 ZCode-A", "kind": "pool018",
        "candidates": len(cand), "in_last_round_train": len(set(rec_by_v) & set(old)),
        "with_same_V_synth": len(set(rec_by_v) & set(by_v)),
        "paired_pool": len(pairs), "unused": len(unused),
        "unused_reasons": dict(Counter(u["reason"] for u in unused)),
        "by_speaker": dict(Counter(p["speaker"] for p in pairs)),
        "by_intent_speaker_min_max": {"groups": len(groups), "min": min(groups.values()),
                                      "max": max(groups.values())},
        "synth_rows_used": len(used_synth),
        "exclusion_sets": {"blocked": len(blocked), "tech371": len(tech371),
                           "pending539": len(pend539), "ban1207": len(ban1207),
                           "iso158_file": len(iso_file)},
        "text_rule": "candidate text == recording_2000 question == chosen synth text",
    }
    (HERE / args.stats_out).write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    with (HERE / args.pairs_out).open("w", encoding="utf-8") as f:
        for p in pairs:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    (HERE / args.unused_out).write_text(json.dumps(unused, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))
    print("unused sample:", unused[:3])


if __name__ == "__main__":
    main()
