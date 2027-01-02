"""Survival: how long a unit of text, a bracket or an option lasts across the versions of a text.

Input: ``changes.parquet`` and ``bracket-fates.parquet`` (``diff.py``), ``documents.parquet``.

unit      a paragraph, option or unnumbered unit. It is followed from the version it first stands
          in (the first version held, or the one that added it) through every pairing of
          ``diff.py`` ('unchanged', 'modified', 'moved', 'renumbered'). The event is 'removed'.
bracket,  followed from the version in which its words were first open (``held_since``) while it
option    stays 'still bracketed' / 'still an option'. The event is its fate when it stops being
          open: 'lifted', 'lifted and reworded', 'kept' or 'deleted'.

Time is counted in version steps: a unit removed between its first and second version lasted 1.
A spell that is still there in the last version held is censored: it was not seen to end. A unit
that first stands in the last version has no step after it and is left out. ``days`` is the time
between the publication dates of the first and last version of the spell, where the index has both.

``table`` is the Kaplan-Meier estimate per group: at each step, how many spells were still under
watch, how many ended, and the share estimated to last beyond it. The groups are the topic of the
unit when it first stands (``wording.topic``): 'energy' (renewables or fossil terms) and 'other'.

Most texts are held in two versions, so most spells can be watched for one step only, and a
'removed' label is only as good as the alignment, which has not passed its eye check. The figures
are provisional. All of this is code; no model is involved.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import diff, wording

OPEN = ("still bracketed", "still an option")
SPELL_COLUMNS = [
    "chain",
    "what",
    "first_id",
    "first_label",
    "topic",
    "group",
    "steps",
    "ended",
    "end",
    "days",
    "text",
]


def _group(topic: str) -> str:
    return "energy" if topic else "other"


def unit_spells(changes: pd.DataFrame) -> list[dict]:
    out = []
    for chain, g in changes.groupby("chain", sort=False):
        pairs = [p for _, p in g.groupby(["from_id", "to_id"], sort=False)]
        live: dict[int, dict] = {}

        def begin(version: int, doc: int, label: str, text: str, chain: str = chain) -> dict:
            top = wording.topic(text)
            return {
                "chain": chain,
                "what": "unit",
                "first_id": int(doc),
                "first_label": label,
                "topic": top,
                "group": _group(top),
                "_start": version,
                "text": text,
            }

        def close(s: dict, version: int, doc: int, ended: bool) -> None:
            steps = version - s.pop("_start")
            if steps > 0:
                out.append(
                    {
                        **s,
                        "steps": steps,
                        "ended": ended,
                        "end": "removed" if ended else "",
                        "_last": int(doc),
                    }
                )

        for k, p in enumerate(pairs, start=1):  # pair k leads from version k-1 to version k
            nxt: dict[int, dict] = {}
            for r in p.to_dict("records"):
                if r["change"] == "added":
                    nxt[r["to_seg"]] = begin(k, r["to_id"], r["to_label"], r["to_text"])
                    continue
                s = live.pop(r["from_seg"], None) or begin(
                    k - 1, r["from_id"], r["from_label"], r["from_text"]
                )
                if r["change"] == "removed":
                    close(s, k, r["to_id"], True)
                else:
                    nxt[r["to_seg"]] = s
            live = nxt
        last = int(pairs[-1]["to_id"].iloc[0])
        for s in live.values():
            close(s, len(pairs), last, False)
    return out


def open_spells(fates: pd.DataFrame) -> list[dict]:
    """Brackets and options. One spell per chain, kind, words and first version."""
    out = []
    f = fates.assign(_text=fates["text"].map(diff.norm), _row=range(len(fates)))
    for (chain, kind, _, first), g in f.groupby(
        ["chain", "kind", "_text", "held_since_id"], sort=False
    ):
        g = g.sort_values("_row")
        final = g[g["from_id"] == g["from_id"].iloc[-1]]
        closed = final[~final["fate"].isin(OPEN)]
        top = wording.topic(g["text"].iloc[0])
        out.append(
            {
                "chain": chain,
                "what": kind,
                "first_id": int(first),
                "first_label": g["label"].iloc[0],
                "topic": top,
                "group": _group(top),
                "steps": int(g["from_id"].nunique()),
                "ended": bool(len(closed)),
                "end": closed["fate"].iloc[0] if len(closed) else "",
                "_last": int(final["to_id"].iloc[0]),
                "text": g["text"].iloc[0],
            }
        )
    return out


def spells(changes: pd.DataFrame, fates: pd.DataFrame, docs: pd.DataFrame) -> pd.DataFrame:
    rows = unit_spells(changes) + open_spells(fates)
    when = pd.to_datetime(docs.set_index("id")["publicationDate"], errors="coerce", utc=True)
    for r in rows:
        a, b = when.get(r["first_id"]), when.get(r.pop("_last"))
        r["days"] = (
            round((b - a).total_seconds() / 86400, 1) if pd.notna(a) and pd.notna(b) else None
        )
    return pd.DataFrame(rows, columns=SPELL_COLUMNS)


def table(sp: pd.DataFrame, by: tuple[str, ...] = ("what", "group")) -> pd.DataFrame:
    """Kaplan-Meier per group: step, under watch, ended, censored at that step, share lasting."""
    rows = []
    for key, g in sp.groupby(list(by)):
        share = 1.0
        for t in range(1, int(g["steps"].max()) + 1):
            watched = int((g["steps"] >= t).sum())
            ended = int(((g["steps"] == t) & g["ended"]).sum())
            if not watched:
                break
            share *= 1 - ended / watched
            rows.append(
                {
                    **dict(zip(by, key if isinstance(key, tuple) else (key,), strict=True)),
                    "step": t,
                    "under_watch": watched,
                    "ended": ended,
                    "censored": int(((g["steps"] == t) & ~g["ended"]).sum()),
                    "share_lasting_beyond": round(share, 3),
                }
            )
    return pd.DataFrame(rows)


def run(study: Path) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    sp = spells(
        pd.read_parquet(out_root / "changes.parquet"),
        pd.read_parquet(out_root / "bracket-fates.parquet"),
        pd.read_parquet(out_root / "documents.parquet"),
    )
    sp.to_parquet(out_root / "survival-spells.parquet", index=False)
    km = table(sp)
    km.to_csv(out_root / "survival-table.csv", index=False)
    ends = sp[sp["ended"]].groupby(["what", "group", "end"]).size()
    return {
        "spells": {k: int(v) for k, v in sp["what"].value_counts().items()},
        "by_group": {
            f"{w} / {g}": int(n) for (w, g), n in sp.groupby(["what", "group"]).size().items()
        },
        "watched_more_than_one_step": int((sp["steps"] > 1).sum()),
        "ends": {f"{w} / {g} / {e}": int(n) for (w, g, e), n in ends.items()},
        "table": str(out_root / "survival-table.csv"),
        "status": "provisional: the alignment has not passed its eye check",
    }
