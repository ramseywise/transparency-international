"""Look one case up on the web in one pass, and check its quote in code. The general tool.

A study supplies what is its own: the prompt (an agent file), how a case is put to the model, which
fields and values a reply may hold, and where the records are kept. What is the same for every study
is in three modules, and this one gives them a single name (the import path used since 2026-12-07):

  lookup.py    ask (one API call with server web search and fetch; a refusal or a reply without
               JSON raises NoAnswer) and check (re-opens the cited page, tests the quote is on it)
  records.py   write (one JSON record per case, written whole or not at all), load, saved,
               held_keys (keys never sent to a search until a person releases them)
  runs.py      run_all (several cases at a time; an error saves nothing), outcome (how each case
               ended, by name), manifest (one line per run: command, commit, model, counts, cost)

The unfccc delegates study uses it from ti.studies.unfccc_delegates.lookups.one_pass. A new study writes its
own small module of the same shape: a `clean` for its fields, a `case_prompt`, its folders.
"""

from ti.tools.web.lookup import API_TOOLS, CLIENT, NoAnswer, ask, check, system_prompt  # noqa: F401
from ti.tools.web.pages import NOT_ON_PAGE, NOT_OPENED, ON_PAGE  # noqa: F401  (one vocabulary)
from ti.tools.web.records import CouldNotSave, held_keys, load, saved, write  # noqa: F401
from ti.tools.web.runs import (  # noqa: F401
    FAILED_OUTCOMES,
    SAVED_OUTCOMES,
    manifest,
    outcome,
    past_cost_per_case,
    run_all,
)
