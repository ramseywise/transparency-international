"""Everything that goes to the web, shared by every study.

`pages.py` opens a page, keeps
its text as the dated snapshot, and checks that a quote is on it: it holds the one vocabulary for a
checked quote (ON_PAGE, NOT_ON_PAGE, NOT_OPENED) and the one HTTP client. `page_cache.py` is the
study-wide store of fetched pages.

`one_pass.py` looks one case up: one API call with web search, the quote checked against its page in
code, one JSON record per case, held keys never sent, one line per run in the run log. `llm.py` is its
model call (retries, token and cost count, the model an agent file pins); `codebook.py` reads a
study's codebook.

A study supplies its prompt, its fields and its folders in its own module
(for example ti.studies.unfccc_delegates.lookups.one_pass).
"""
