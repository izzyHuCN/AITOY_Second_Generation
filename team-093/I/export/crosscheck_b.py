"""093 I: cross-check I/export/slots.csv with B's slots.csv when it exists.

B columns per B task: slot,id,answer_id,normalized,sha256 (sha256 = answer PCM).
Joins on slot; compares id, answer_id, sha256; writes b_mismatch.csv and b_crosscheck.json.
If B has not delivered yet, records pending state and exits 0.
"""
from __future__ import annotations
import csv
import datetime
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
I_ROOT = HERE.parent
D0 = I_ROOT.parent.parent
SLOTS = HERE / "slots.csv"
B_CANDIDATES = [D0 / "093" / "B" / name / "slots.csv" for name in ("export", "ready", "merged")]
OUT_JSON = HERE / "b_crosscheck.json"
OUT_CSV = HERE / "b_mismatch.csv"
B_COLUMNS = ["slot", "id", "answer_id", "normalized", "sha256"]


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def read_csv_bytes(data):
    text = data.decode("utf-8-sig")
    r = csv.DictReader(io.StringIO(text, newline=""))
    return r.fieldnames, list(r)


def main():
    ours_bytes = SLOTS.read_bytes()
    our_fields, ours = read_csv_bytes(ours_bytes)
    assert len(ours) == 7000
    found = None
    for c in B_CANDIDATES:
        if c.is_file():
            found = c
            break
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    if found is None:
        out = dict(
            status="pending_B_not_delivered", checked_utc=now,
            searched=[str(p).replace("\\", "/") for p in B_CANDIDATES],
            ours_slots_csv_sha256=sha_bytes(ours_bytes), ours_rows=7000,
            note="B 的 slots.csv 尚未交付；依据 093 转发入口，若 I 已交付，B 与 I 的全量交叉核对可由 C 完成。脚本 receipts 见本目录 crosscheck_b.py。",
        )
        OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        OUT_CSV.write_text("slot,field,ours,theirs\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    b_bytes = found.read_bytes()
    b_fields, b_rows = read_csv_bytes(b_bytes)
    missing_cols = [c for c in B_COLUMNS if c not in (b_fields or [])]
    mismatches = []
    summary_errors = []
    if missing_cols:
        summary_errors.append(f"B columns missing: {missing_cols}")
    b_map = {}
    for i, r in enumerate(b_rows):
        try:
            slot = int(r["slot"])
        except Exception:
            summary_errors.append(f"row {i}: non-integer slot")
            continue
        if slot in b_map:
            summary_errors.append(f"duplicate slot {slot} in B")
        b_map[slot] = r
    ours_map = {int(r["slot"]): r for r in ours}
    for slot in sorted(set(ours_map) | set(b_map)):
        o = ours_map.get(slot)
        b = b_map.get(slot)
        if o is None or b is None:
            mismatches.append(dict(slot=slot, field="presence", ours="present" if o else "missing",
                                   theirs="present" if b else "missing"))
            continue
        for field in ("id", "answer_id", "sha256"):
            ov = o.get(field, "")
            bv = b.get(field, "") if field in b else "<column missing>"
            if ov != bv:
                mismatches.append(dict(slot=slot, field=field, ours=ov, theirs=bv))
        if "normalized" in b and not (b.get("normalized") or "").strip():
            mismatches.append(dict(slot=slot, field="normalized_empty", ours="", theirs=""))
    rows_summary = dict(
        b_slots_csv=str(found).replace("\\", "/"), b_slots_csv_sha256=sha_bytes(b_bytes),
        b_rows=len(b_rows), b_fields=b_fields, ours_rows=len(ours), matched_slots=7000 - len(
            {m["slot"] for m in mismatches}),
        mismatch_fields=len(mismatches), mismatched_slots=len({m["slot"] for m in mismatches}),
        errors=summary_errors,
    )
    ok = (len(b_rows) == 7000 and not missing_cols and len(mismatches) == 0 and not summary_errors)
    out = dict(status="matched" if ok else "MISMATCH", checked_utc=now, **rows_summary,
               mismatch_list_sha256=None, note="全量连接按 slot 进行；比较 id、answer_id、sha256（回答 PCM 摘要）。normalized 仅检查非空，不在本表核对语义。")
    lines = ["slot,field,ours,theirs\n"]
    for m in mismatches:
        def q(v):
            v = str(v)
            return '"' + v.replace('"', '""') + '"' if any(c in v for c in ',"\n') else v
        lines.append(f"{m['slot']},{q(m['field'])},{q(m['ours'])},{q(m['theirs'])}\n")
    csv_bytes = "".join(lines).encode("utf-8")
    OUT_CSV.write_bytes(csv_bytes)
    out["mismatch_list_sha256"] = sha_bytes(csv_bytes)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
