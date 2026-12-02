"""Merge the 75 whole-library clusters into readable topics and cross-tab them.
Usage: overview.py <LIB> <alltopics.json> <themes.json> <out.csv>   (numpy only, no model)"""
import csv, json, sys
from collections import Counter
import numpy as np, pandas as pd

LIB, CL, TH, OUT = sys.argv[1:5]
cl = json.load(open(CL)); th = json.load(open(TH))["themes"]
theme = {}
if isinstance(th, dict):
    for name, v in th.items():
        for i in (v["members"] if isinstance(v, dict) else v): theme[i] = name.split()[0]
else:
    for t in th:
        for i in t["members"]: theme[i] = (t.get("id") or t.get("name")).split()[0]
ledger = {r["id"]: r for r in map(json.loads, open(f"{LIB}/ledger.jsonl"))}
df = pd.read_parquet(f"{LIB}/data/processed/chunks/passages.parquet")
vec = np.load(f"{LIB}/data/processed/index/vectors.npy")
def v(i):
    x = vec[(df.source_id == i).values].mean(0); return x / np.linalg.norm(x)

TOPICS = {
 "A Climate obstruction & business coalitions (scholarship)": [],
 "B Fossil industry deception & lobbying tactics": [20, 21, 24, 39, 41, 71, 74],
 "C Fossil-fuel presence at COPs (who attends)": [3, 18, 28, 36, 38, 58, 68, 73],
 "D Delegations & the COP format": [6, 25, 47, 48],
 "E Non-state actors & UNFCCC governance": [1, 14, 15, 22, 34],
 "F Conflict of interest, integrity & corruption": [7, 8, 27, 29, 46, 67, 69],
 "G EU lobbying & lobby regulation": [4, 5, 9, 11, 23, 44, 52, 56],
 "H Disinformation & denial discourse": [10, 12, 19],
 "I Other UN venues & sectors (aviation, shipping, plastics, health)": [37, 45, 59, 60, 64],
 "J Method: automated (LLM) annotation & validation": [2, 40, 62, 63],
 "K Method: sector & fossil-finance classification data": [13, 16, 26, 30, 31, 32, 33, 49, 50, 53, 54, 55],
 "L Civil society campaigns & demands": [17, 66, 70, 72],
}
UNREAD = {"levy-egan-sage-scanned"}
of = {}
for t, ks in TOPICS.items():
    for k in ks:
        for m in cl[k]["members"]: of[m] = t
# split the big mixed cluster #0 into three (average linkage) -> A, B, G
m0 = cl[0]["members"]; V0 = np.stack([v(i) for i in m0]); D = 1 - V0 @ V0.T
g = [[k] for k in range(len(m0))]
while len(g) > 3:
    _, a, b = min((D[np.ix_(g[a], g[b])].mean(), a, b) for a in range(len(g)) for b in range(a + 1, len(g)))
    g[a] += g.pop(b)
g.sort(key=len, reverse=True)
for grp, t in zip(g, ["A", "B", "G"]):
    for k in grp: of[m0[k]] = next(x for x in TOPICS if x[0] == t)
# everything else: nearest topic centroid (recorded as such)
allids = [m for c in cl for m in c["members"]]
cent = {t: np.mean([v(i) for i in allids if of.get(i) == t], 0) for t in TOPICS}
placed = []
for i in allids:
    if i in UNREAD: of[i] = "X Not readable yet (scan)"
    elif i not in of:
        x = v(i); of[i] = max(cent, key=lambda t: x @ cent[t] / np.linalg.norm(cent[t])); placed.append(i)

TAGS = ["Q1", "Q2", "Q1+Q2", "method", "context", "none"]
def tag(i):
    q = (ledger.get(i) or {}).get("question") or "none"
    return {"Q1, Q2": "Q1+Q2", "Q2, context": "Q2"}.get(q, q)
rows = []
for t in list(TOPICS) + ["X Not readable yet (scan)"]:
    mem = [i for i in allids if of[i] == t]; new = [i for i in mem if i in theme]
    c = Counter(tag(i) for i in mem if i not in theme)
    rows.append({"topic": t, "total": len(mem), "existing": len(mem) - len(new),
                 **{k: c.get(k, 0) for k in TAGS}, "new": len(new),
                 "new_by_theme": " ".join(f"{a}:{n}" for a, n in sorted(Counter(theme[i] for i in new).items())),
                 "placed_by_nearest": sum(i in placed for i in mem)})
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
tot = {k: sum(r[k] for r in rows) for k in ["total", "existing", "new"]}
print(pd.DataFrame(rows).to_string(index=False)); print(tot, "placed by nearest:", len(placed))
if len(sys.argv) > 5:  # id -> topic letter, and letter -> label, for the source map
    json.dump({"of": {i: t.split()[0] for i, t in of.items()}, "placed": placed,
               "labels": {t.split()[0]: t.split(" ", 1)[1] for t in list(TOPICS) + ["X Not readable yet (scan)"]}},
              open(sys.argv[5], "w"), indent=1)
