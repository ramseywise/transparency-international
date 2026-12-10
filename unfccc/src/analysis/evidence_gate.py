"""Check each saved evidence record against the pages it cites, before it is classified.

The evidence-finder reads pages through a fetch tool that can hand back a summary rather than
the page's text, so some quotes it stores are not on the page (wave 2 batch 1: 4 to 5 of about
70). This opens each cited page again (the wave's page cache) and looks for each quote, the way
`lookup.verify` does. An item whose quote is not on the page is moved, unchanged, from
`evidence` to `set_aside`, with the reason; it is never edited or deleted. An item whose page
cannot be read again is kept and marked "could not check". `activity.text` is held to the same
standard: if it is not on its page, it moves to `activity.text_set_aside` and `text` becomes
null. An item or activity text taken from a site that copies register data (wave_save.AGGREGATORS)
is set aside the same way, without fetching it; on a record already gated, only this step runs.
The classifier then reads only what was found again. The status is not changed.

Run from the workspace root, after saving and before org-classifier:
    PYTHONPATH=unfccc/src uv run python -I -m analysis.evidence_gate <wave> <case> [<case> ...]
A record already gated is left as it is. Prints one line per record.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from urllib.parse import urlparse

from analysis.wave_inputs import BASE
from analysis.wave_save import AGGREGATORS
from lookup import page_cache, registries
from web import pages

COPY_REASON = "page from a site that copies register data, not a source"


def is_copy_site(url: str | None) -> bool:
    """True for a page on one of the sites that copy register data (wave_save.AGGREGATORS),
    or any subdomain of one."""
    host = (urlparse(url or "").hostname or "").lower()
    return any(host == a or host.endswith("." + a) for a in AGGREGATORS)


def set_aside_copies(rec: dict) -> dict:
    """The record with every item, and the activity text, taken from a copy site set aside,
    unchanged, with the reason (wave 3 batch 3, W3-188). Safe to run on a record already gated:
    items already set aside are not touched, and the gate counts are brought up to date."""
    kept, aside = [], list(rec.get("set_aside") or [])
    for item in rec.get("evidence") or []:
        if is_copy_site(item.get("source_url")):
            aside.append(dict(item, set_aside_reason=COPY_REASON))
        else:
            kept.append(item)
    rec = dict(rec, evidence=kept, set_aside=aside)
    act = rec.get("activity")
    if isinstance(act, dict) and act.get("text") and is_copy_site(act.get("source_url")):
        rec["activity"] = dict(act, text=None, text_set_aside=act["text"])
        if "gate" in rec:
            rec["gate"] = dict(rec["gate"], activity_text="set aside: copy site")
    if "gate" in rec:
        rec["gate"] = dict(rec["gate"], kept=len(kept), set_aside=len(aside),
                           could_not_check=sum(i.get("check") == "could not check" for i in kept))
    return rec


def gate(rec: dict, fetched: dict[str, dict]) -> dict:
    """The record with the items from copy sites, and those not found on their page, set aside.
    `fetched` maps each url to the page as `web.pages.fetch` returns it."""
    def readable(url):
        p = fetched.get(url) or {}
        return p.get("ok") and not pages.needs_browser(p)

    copy_activity = False
    act0 = rec.get("activity")
    if isinstance(act0, dict) and act0.get("text") and is_copy_site(act0.get("source_url")):
        copy_activity = True
    rec = set_aside_copies(rec)
    kept, aside, unchecked = [], list(rec.get("set_aside") or []), 0
    for item in rec.get("evidence") or []:
        url = item.get("source_url")
        if not readable(url):
            kept.append(dict(item, check="could not check"))
            unchecked += 1
        elif pages.quote_on_page(item.get("quote") or "", fetched[url]["text"]):
            kept.append(item)
        else:
            aside.append(dict(item, set_aside_reason="quote not on the page as fetched again"))
    rec = dict(rec, evidence=kept, set_aside=aside)
    act = rec.get("activity")
    act_note = "set aside: copy site" if copy_activity else "not checked"
    if isinstance(act, dict) and act.get("text"):
        url = act.get("source_url")
        if not readable(url):
            act_note = "could not check"
        elif pages.quote_on_page(act["text"], fetched[url]["text"]):
            act_note = "found on page"
        else:
            rec["activity"] = dict(act, text=None, text_set_aside=act["text"])
            act_note = "set aside: not on the page as fetched again"
    rec["gate"] = {"checked": pages.today(), "kept": len(kept), "set_aside": len(aside),
                   "could_not_check": unchecked, "activity_text": act_note}
    return rec


def urls_of(rec: dict) -> set[str]:
    out = {i.get("source_url") for i in rec.get("evidence") or [] if i.get("source_url")}
    act = rec.get("activity")
    if isinstance(act, dict) and act.get("text") and act.get("source_url"):
        out.add(act["source_url"])
    return {u for u in out if not is_copy_site(u)}


def main() -> None:
    wave, cases = int(sys.argv[1]), sys.argv[2:]
    folder = BASE / f"wave{wave}"
    cache = page_cache.choose(folder)      # an old wave keeps its own copy
    with registries.client() as http:
        for case in cases:
            path = folder / "evidence" / f"{case}.json"
            rec = json.loads(path.read_text())
            if "gate" in rec:
                before = len(rec.get("set_aside") or [])
                rec = set_aside_copies(rec)
                moved = len(rec["set_aside"]) - before
                if moved or rec["gate"].get("activity_text") == "set aside: copy site":
                    path.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
                print(f"{case} already gated; copy-site items now set aside: {moved}")
                continue
            fetched = {u: pages.fetch(u, http, cache) for u in sorted(urls_of(rec))}
            rec = gate(rec, fetched)
            path.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
            g = rec["gate"]
            print(f"{case} kept={g['kept']} set_aside={g['set_aside']} "
                  f"could_not_check={g['could_not_check']} activity={g['activity_text']}")


if __name__ == "__main__":
    main()
