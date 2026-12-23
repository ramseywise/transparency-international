"""uv run python -I -m ti.tools.libmap build --out <folder> | topics <study> [--cut 0.25]"""

from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from ti.tools.libmap.graph import K, mean_vectors, write
from ti.tools.libmap.topics import clusters, distinctive_terms
from ti.tools.library import paths


def draft_topics(study: str, cut: float) -> None:
    lib = paths.library(study)
    df = pd.read_parquet(lib / paths.PASSAGES)
    ids = sorted(df.source_id.unique())
    V = mean_vectors(df, np.load(lib / paths.VECTORS), ids)
    texts = df.groupby("source_id").text.apply(list).to_dict()
    title = df.groupby("source_id").title.first()
    for n, members in enumerate(clusters(V, cut), 1):
        m = [ids[k] for k in members]
        print(f"\n## {n} ({len(m)}): {', '.join(distinctive_terms(texts, m))}")
        for i in m[:12]:
            print(f"   {i}: {str(title.get(i, ''))[:90]}")
        if len(m) > 12:
            print(f"   ... and {len(m) - 12} more")


def main() -> None:
    ap = argparse.ArgumentParser(prog="libmap")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write graph.json and index.html into a folder")
    b.add_argument("--out", required=True)
    b.add_argument("--k", type=int, default=K)
    b.add_argument(
        "--all-indexed",
        action="store_true",
        help="also draw indexed sources that have no reading record yet",
    )
    t = sub.add_parser("topics", help="draft clusters of one study's library, to name")
    t.add_argument("study")
    t.add_argument("--cut", type=float, default=0.25)
    a = ap.parse_args()
    if a.cmd == "build":
        G = write(a.out, k=a.k, only_read=not a.all_indexed)
        for s, info in G["meta"]["studies"].items():
            print(
                f"{s}: {info['sources']} sources, {info['read']} read, "
                f"{info['placed']} placed by nearest topic"
            )
        cites = sum(e["type"] == "cites" for e in G["edges"])
        print(f"total: {G['meta']['sources']} sources, {len(G['edges'])} edges ({cites} cites)")
    else:
        draft_topics(a.study, a.cut)


if __name__ == "__main__":
    main()
