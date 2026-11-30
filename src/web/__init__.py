"""Web search and page fetching run by code, shared by every study.

`search.py` sends queries to the search service and caches each answer; `pages.py` opens a page,
keeps its text as the dated snapshot, and checks that a quote is on it. A study's own lookup code
(for example `unfccc/src/lookup/`) uses these and keeps its own prompts, codebook and rules.
"""
