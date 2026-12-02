"""Cluster the whole library; per cluster: size, question tags, new count, terms, titles."""
import json, math, re, sys
from collections import Counter
import numpy as np, pandas as pd
LIB, NEW, OUT = sys.argv[1:4]; CUT = float(sys.argv[4])
new = set(open(NEW).read().split())
df = pd.read_parquet(f"{LIB}/data/processed/chunks/passages.parquet")
vec = np.load(f"{LIB}/data/processed/index/vectors.npy")
led = {r["id"]: r for r in map(json.loads, open(f"{LIB}/ledger.jsonl"))}
ids = sorted(df.source_id.unique())
V = np.stack([vec[(df.source_id == i).values].mean(0) for i in ids]); V /= np.linalg.norm(V, axis=1, keepdims=True)
S = V @ V.T; title = df.groupby("source_id").title.first().to_dict()
D = 1 - S; cl = [[k] for k in range(len(ids))]
while True:
    best = (9, 0, 0)
    for a in range(len(cl)):
        for b in range(a + 1, len(cl)):
            d = D[np.ix_(cl[a], cl[b])].mean()
            if d < best[0]: best = (d, a, b)
    if best[0] > CUT: break
    cl[best[1]] += cl.pop(best[2])
STOP = set("""the of and to in a is that for on as by with are be this from or it an at which their was were has have not its they but can also more these such than other been between how into our there may one two all who what when would will about we us he she his her them those within upon however both while use used using through over et al pp doi www http https org com page""".split())
words = lambda t: [w for w in re.findall(r"[a-z][a-z-]{2,}", t.lower()) if w not in STOP]
per = {s: Counter(w for t in g.text for w in words(t)) for s, g in df.groupby("source_id")}
bg = sum(per.values(), Counter()); N = sum(bg.values())
def q(i):
    x = ((led.get(i) or {}).get("question") or "").replace(" ", "")
    return "Q1+Q2" if x.startswith("Q1,Q2") else "Q2" if x.startswith("Q2") else x or "none"
out = []
for m in sorted(cl, key=len, reverse=True):
    mids = [ids[k] for k in m]; fg = sum((per[x] for x in mids), Counter()); n = sum(fg.values())
    dfc = Counter(w for x in mids for w in per[x])
    sc = {w: math.log((c+1)/(n+1)) - math.log((bg[w]+1)/(N+1)) for w, c in fg.items() if c >= 10 and dfc[w] >= max(1, len(mids)//3)}
    out.append({"size": len(mids), "new": sum(x in new for x in mids), "q": Counter(q(x) for x in mids if x not in new),
                "terms": sorted(sc, key=sc.get, reverse=True)[:10], "members": mids,
                "titles": [("*" if x in new else "") + str(title[x])[:70] for x in mids]})
json.dump(out, open(OUT, "w"), indent=1, default=dict)
for n, c in enumerate(out):
    print(f"\n#{n} size {c['size']} new {c['new']} {dict(c['q'])}\n  {' '.join(c['terms'])}")
    for t in c["titles"][:7]: print("   ", t)
