"""Build graph.json for the library map: nodes = indexed sources, edges = citations + similarity."""
import json, glob, os, sys
import numpy as np, pandas as pd

LIB = sys.argv[1]  # literature/unfccc
OUT = sys.argv[2]
TH = json.load(open(sys.argv[3]))["themes"] if len(sys.argv) > 3 else {}  # optional provisional themes
THEME = {m: k for k, t in TH.items() for m in t["members"]}

df = pd.read_parquet(f"{LIB}/data/processed/chunks/passages.parquet")
vec = np.load(f"{LIB}/data/processed/index/vectors.npy")
assert len(df) == len(vec)
ledger = {}
for line in open(f"{LIB}/ledger.jsonl"):
    r = json.loads(line)
    ledger[r["id"]] = r
records = {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(f"{LIB}/records/*.json")}

ids = sorted(df.source_id.unique())
V = np.stack([vec[(df.source_id == i).values].mean(0) for i in ids])
V /= np.linalg.norm(V, axis=1, keepdims=True)
S = V @ V.T
np.fill_diagonal(S, -1)

def topic(q):
    q = (q or "").replace(" ", "")
    if q.startswith("Q1,Q2"): return "Q1+Q2"
    if q.startswith("Q2,"): return "Q2"
    return q or "unknown"

nodes = []
for i in ids:
    L = ledger.get(i, {}); R = records.get(i, {}); c = R.get("citation", {})
    nodes.append({
        "id": i,
        "title": c.get("title") or L.get("title") or df[df.source_id == i].title.iloc[0] or i,
        "year": c.get("year") or L.get("year"),
        "kind": L.get("source_type") or "unknown",
        "topic": topic(L.get("question")),
        "read": bool(R),
        "question": (R.get("question") or "")[:400],
        "terms": [d.get("term") for d in R.get("definitions", []) if d.get("term")][:12],
        "url": c.get("doi_or_url") or L.get("doi_or_url"),
        "passages": int((df.source_id == i).sum()),
        "theme": THEME.get(i, "existing"),
        "lead": any("lead researcher" in f for f in (L.get("found_via") or [])),
    })

idset = set(ids); edges = {}
for i in ids:
    for f in ledger.get(i, {}).get("found_via") or []:
        src = f.split(" (")[0]
        if src in idset and src != i:
            edges[tuple(sorted((src, i)))] = {"source": src, "target": i, "type": "cites"}
K, idx = 3, {x: n for n, x in enumerate(ids)}
for a, i in enumerate(ids):
    for b in np.argsort(-S[a])[:K]:
        key = tuple(sorted((i, ids[b])))
        if key not in edges:
            edges[key] = {"source": i, "target": ids[b], "type": "similar", "score": round(float(S[a, b]), 3)}

json.dump({"nodes": nodes, "edges": list(edges.values()),
           "meta": {"sources": len(ids), "read": sum(n["read"] for n in nodes), "k": K, "themes": {k: t["label"] for k, t in TH.items()}}},
          open(OUT, "w"), ensure_ascii=False)
from collections import Counter
print(len(nodes), "nodes", Counter(e["type"] for e in edges.values()), Counter(n["topic"] for n in nodes), Counter(n["kind"] for n in nodes))
