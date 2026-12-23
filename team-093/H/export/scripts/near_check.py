"""Near-neighbor check for 093/H against frozen 092 combined.csv using the local MiniLM teacher.
Usage: near_check.py <draft_rows.json> [<out.json>]
Read-only with respect to 092/090; writes only under 093/H.
"""
from pathlib import Path
import csv, json, re, math, sys, io, hashlib
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
import torch
from torch.nn import functional as F
from functools import lru_cache

P = Path(__file__).resolve()
H = P.parents[2] if P.parent.name == "scripts" else P.parents[1]
D0 = H.parents[1]
O = D0 / "052" / "control"
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
src = (O / "minilm.py").read_text("utf8")
exec(src[src.index("from functools"):src.index("if __name__")])

def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def norm(t):
    return " ".join(re.findall("[a-z0-9]+", t.lower().replace("'", "").replace("\u2019", "")))

def main():
    draft_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    new = json.loads(draft_path.read_text("utf-8"))
    old = read_csv(D0 / "092" / "content" / "combined.csv")
    e = torch.load(D0 / "090" / "content" / "emb.pt", map_location="cpu", weights_only=True)
    e.update(torch.load(D0 / "092" / "content" / "cache.pt", map_location="cpu", weights_only=True))
    teacher = Teacher()
    texts = [t for r in new for t in [r["question"], r["answer"], r["question"] + " " + r["answer"]]]
    missing = list(dict.fromkeys(t for t in texts if t not in e))
    if missing:
        print("encoding new texts:", len(missing), flush=True)
        vecs = teacher.encode(missing)
        for t, v in zip(missing, vecs):
            e[t] = v
    Xo = torch.stack([e[t] for r in old for t in [r["question"], r["answer"], r["question"] + " " + r["answer"]]]).view(len(old), 3, -1)
    Xn = torch.stack([e[t] for t in texts]).view(len(new), 3, -1)
    q = Xn[:, 0] @ Xo[:, 0].T
    a = Xn[:, 1] @ Xo[:, 1].T
    j = Xn[:, 2] @ Xo[:, 2].T
    h = torch.maximum(q, torch.maximum(a - 0.055, j))
    norm_old_q = {norm(r["question"]): r["id"] for r in old}
    norm_old_a = {norm(r["answer"]): r["id"] for r in old}
    norm_old_qa = {(norm(r["question"]), norm(r["answer"])): r["id"] for r in old}
    pairs = []
    for i, r in enumerate(new):
        hi = int(h[i].argmax())
        qi = int(q[i].argmax()); ai = int(a[i].argmax()); ji = int(j[i].argmax())
        row = dict(id=r["id"], question=r["question"], answer=r["answer"],
                   max_score=round(float(h[i, hi]), 4),
                   near_id=old[hi]["id"], near_q=old[hi]["question"], near_a=old[hi]["answer"],
                   q_sim=round(float(q[i, hi]), 4), a_sim=round(float(a[i, hi]), 4), j_sim=round(float(j[i, hi]), 4),
                   q_max=round(float(q[i, qi]), 4), q_max_id=old[qi]["id"], q_max_text=old[qi]["question"],
                   a_max=round(float(a[i, ai]), 4), a_max_id=old[ai]["id"], a_max_text=old[ai]["answer"],
                   j_max=round(float(j[i, ji]), 4), j_max_id=old[ji]["id"], j_max_text=old[ji]["question"] + " " + old[ji]["answer"])
        pairs.append(row)
    flags = []
    for r in new:
        if norm(r["question"]) in norm_old_q: flags.append((r["id"], "dup_q", norm_old_q[norm(r["question"])]))
        if norm(r["answer"]) in norm_old_a: flags.append((r["id"], "dup_a", norm_old_a[norm(r["answer"])]))
        if (norm(r["question"]), norm(r["answer"])) in norm_old_qa: flags.append((r["id"], "dup_qa", norm_old_qa[(norm(r["question"]), norm(r["answer"]))]))
    seen = {}
    for r in new:
        for col in ("question", "answer"):
            k = norm(r[col])
            if k in seen: flags.append((r["id"], "within_" + col[0], seen[k]))
            seen[k] = r["id"]
    scores = sorted([p["max_score"] for p in pairs], reverse=True)
    print("new rows", len(new), "flags", flags[:20], "flag_count", len(flags))
    for th in (0.72, 0.68, 0.64, 0.60, 0.55):
        print("score>=%.2f: %d" % (th, sum(1 for s in scores if s >= th)))
    print("top 15:")
    for p in sorted(pairs, key=lambda x: -x["max_score"])[:15]:
        print(p["max_score"], p["id"], "|", p["question"], "||", p["near_id"], p["near_q"])
        print("    q=%.3f a=%.3f j=%.3f qmax=%.3f(%s) amax=%.3f jmax=%.3f" % (p["q_sim"], p["a_sim"], p["j_sim"], p["q_max"], p["q_max_id"], p["a_max"], p["j_max"]))
    if out_path:
        out_path.write_text(json.dumps(dict(pairs=pairs, flags=flags), ensure_ascii=False, indent=1), "utf-8")
        print("wrote", out_path)

if __name__ == "__main__":
    main()
