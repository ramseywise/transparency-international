"""The source map: one picture of every study's literature library.

Each dot is an indexed source; lines are citation links (from the ledger's ``found_via``) and
the closest texts (cosine similarity of the mean passage vectors). Sources are grouped by the
study's research question, by source type, or by library topic.

    graph.py    builds graph.json from every ``<study>/literature/`` library
    topics.py   library topics: clustering for a first draft, nearest-topic placement after
    page/       the map page (d3) that reads graph.json; published as a claude.ai artifact
    original/   the scripts and data of the first UNFCCC map (2026-11-27), kept for reference

What each study contributes beyond its library is in ``<study>/literature/map.json``: the
study's name, the labels of its questions, and its named library topics. Library topics are the
assistant's provisional groupings by text similarity, not research decisions.

    uv run python -I -m ti.tools.libmap build --out <folder>    graph.json + index.html, ready to publish
    uv run python -I -m ti.tools.libmap topics <study>          draft clusters, to name a study's topics
"""
