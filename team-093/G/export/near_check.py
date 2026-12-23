# -*- coding: utf-8 -*-
"""Local lexical near-neighbour audit for G (no network, no model weights).
Pure numpy/scipy TF-IDF: word unigram+bigram and char 3-5 cosine, max of both.
Compares question (q), answer (a) and joint (j) text against 092 combined
(all 7000) and against the other 649 new G rows.
Run: python -B 093/G/export/near_check.py
"""
import csv, sys, io, re, math, collections
from pathlib import Path
import numpy as np
from scipy.sparse import csr_matrix

G = Path(__file__).resolve().parents[1]
D0 = G.parents[1]
EXPORT = G / "export"
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

def load(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

old = load(D0 / "092" / "content" / "combined.csv")
new = load(EXPORT / "input.csv")
print("old", len(old), "new", len(new))

WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
def word_feats(t):
    words = WORD.findall(t.lower())
    feats = collections.Counter(words)
    for a, b in zip(words, words[1:]):
        feats[a + " " + b] += 1
    return feats
def char_feats(t):
    s = " " + " ".join(WORD.findall(t.lower())) + " "
    feats = collections.Counter()
    for n in (3, 4, 5):
        for i in range(len(s) - n + 1):
            g = s[i:i+n]
            if g.strip():
                feats[g] += 1
    return feats

class Vec:
    def __init__(self, feats_fn):
        self.fn = feats_fn
    def fit_transform(self, docs):
        self.tf = [self.fn(d) for d in docs]
        df = collections.Counter()
        for f in self.tf:
            df.update(f.keys())
        N = len(docs)
        self.idf = {k: math.log((1 + N) / (1 + v)) + 1 for k, v in df.items()}
        rows, cols, data = [], [], []
        for i, f in enumerate(self.tf):
            for k, v in f.items():
                rows.append(i); cols.append(k); data.append((1 + math.log(v)) * self.idf[k])
        vocab = {k: j for j, k in enumerate(sorted(self.idf))}
        cols = [vocab[k] for k in cols]
        M = csr_matrix((data, (rows, cols)), shape=(len(docs), len(vocab)))
        norms = np.sqrt(M.multiply(M).sum(axis=1)).A1
        norms[norms == 0] = 1
        return csr_matrix(M.multiply(1 / norms[:, None]))

def sim_pair(a_docs, b_docs, feats_fn):
    va = Vec(feats_fn); vb = Vec(feats_fn)
    allf = a_docs + b_docs
    # fit jointly: use vendor fit on all then re-slice is easier: compute on all, split rows
    v = Vec(feats_fn)
    M = v.fit_transform(allf)
    A = M[:len(a_docs)]; B = M[len(a_docs):]
    return (B @ A.T).toarray()

old_q = [r["question"] for r in old]; old_a = [r["answer"] for r in old]; old_j = [r["question"] + " || " + r["answer"] for r in old]
new_q = [r["question"] for r in new]; new_a = [r["answer"] for r in new]; new_j = [r["question"] + " || " + r["answer"] for r in new]

def both(old_d, new_d):
    return np.maximum(sim_pair(old_d, new_d, word_feats), sim_pair(old_d, new_d, char_feats))

qs = both(old_q, new_q); qas = both(old_a, new_a); js = both(old_j, new_j)
print("matrices", qs.shape, qas.shape, js.shape)

rows = []
for i, r in enumerate(new):
    j = int(np.argmax(qs[i])); bq = float(qs[i, j])
    ja = int(np.argmax(qas[i])); ba = float(qas[i, ja])
    jj = int(np.argmax(js[i])); bj = float(js[i, jj])
    cand = [("q", bq, old[j]), ("a", max(0.0, ba - 0.055), old[ja]), ("j", bj, old[jj])]
    kind, score, o = max(cand, key=lambda x: x[1])
    rows.append(dict(id=r["id"], question=r["question"], answer=r["answer"], scene=r["scene"], kind=kind, score=round(score, 4),
                     q_sim=round(bq, 4), a_sim=round(ba, 4), j_sim=round(bj, 4),
                     old_id=o["id"], old_question=o["question"], old_answer=o["answer"], old_domain=o["domain"]))
rows.sort(key=lambda x: -x["score"])
with (EXPORT / "near_old_top.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

iq = both(new_q, new_q); ia = both(new_a, new_a); ij = both(new_j, new_j)
np.fill_diagonal(iq, -1); np.fill_diagonal(ia, -1); np.fill_diagonal(ij, -1)
irows = []
for i, r in enumerate(new):
    k = int(np.argmax(iq[i])); bq = float(iq[i, k])
    ka = int(np.argmax(ia[i])); ba = float(ia[i, ka])
    kj = int(np.argmax(ij[i])); bj = float(ij[i, kj])
    cand = [("q", bq, new[k]), ("a", max(0.0, ba - 0.055), new[ka]), ("j", bj, new[kj])]
    kind, score, o = max(cand, key=lambda x: x[1])
    irows.append(dict(id=r["id"], question=r["question"], answer=r["answer"], scene=r["scene"], kind=kind, score=round(score, 4),
                     q_sim=round(bq, 4), a_sim=round(ba, 4), j_sim=round(bj, 4),
                     other_id=o["id"], other_question=o["question"], other_answer=o["answer"]))
irows.sort(key=lambda x: -x["score"])
with (EXPORT / "near_new_top.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(irows[0].keys())); w.writeheader(); w.writerows(irows)

print("\nTop new vs old (combined lexical score):")
for r in rows[:70]:
    print(f"{r['score']:.3f} {r['kind']} {r['id']} [{r['scene']}] {r['question']} || A: {r['answer']}  <=>  {r['old_id']} {r['old_question']} || A: {r['old_answer']}")
print("\nTop new vs new:")
for r in irows[:35]:
    print(f"{r['score']:.3f} {r['kind']} {r['id']} {r['question']} <=> {r['other_id']} {r['other_question']} || A: {r['answer']} / {r['other_answer']}")
for th in (0.4, 0.5, 0.6, 0.7, 0.8):
    print("new-vs-old score>=", th, sum(1 for r in rows if r["score"] >= th), "| new-vs-new", sum(1 for r in irows if r["score"] >= th))
