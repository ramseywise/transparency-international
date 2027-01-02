"""Two reader reports from the proceedings tables: one general, one for the EU and its member states.

Nothing is computed here that the earlier steps did not already write: this step counts rows of
their tables, draws the counts with the shared chart helper, and copies exact Bulletin sentences
with their issue, day and page. It writes, overwriting at each run::

    data/output/proceedings/general/report.md, charts/<name>.png|svg|csv, tables/<name>.csv
    data/output/proceedings/eu/report.md,      charts/<name>.png|svg|csv, tables/<name>.csv

Every number printed in a ``report.md`` is in ``tables/numbers.csv`` or in the CSV beside a
chart. The folder is inside ``data/`` and so is not tracked or published: the reports quote the
Bulletin, which may be read here but not passed on (decision log, 2027-01-02).

Status of everything written: provisional. The alignment has not passed its eye check, no
wording candidate or Bulletin sentence has been marked by a person, and no independent check has
been run. The reports say so at the top.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from ti.tools import charts

from . import enb, episodes, group_statements, groups, wording

OUT = "data/output/proceedings"
EU_GROUP = "group: EU"
STATUS = (
    "**Status: provisional and unchecked.** Made by code from the first run. The alignment of "
    "versions has not passed its eye check, no wording change or Bulletin sentence has been "
    "marked by a person, and no independent check has been run. Counts of words are leads to "
    "read, not findings."
)
TEXT_SOURCE = (
    "Source: versions of negotiating texts on the UNFCCC documents portal, COP31, compared by "
    "code. Provisional, not yet eye-checked."
)
ENB_SOURCE = (
    "Source: Earth Negotiations Bulletin, the ten daily issues reporting 9 to 19 November 2026, "
    "searched by code. A count of sentences, not of positions. Provisional."
)
TIER_SOURCE = (
    "Source: part one table energy_by_delegation_badge.csv (tier 1 and tier 2, documented); "
    "Bulletin sentence counts as above. Provisional."
)
SHORT = {"United Kingdom of Great Britain and Northern Ireland": "United Kingdom"}
KINDS = {
    "added": "Added",
    "removed": "Removed",
    "modified": "Reworded",
    "moved": "Moved or renumbered",
    "renumbered": "Moved or renumbered",
    "unchanged": "Unchanged",
}
KIND_ORDER = ["Added", "Removed", "Reworded", "Moved or renumbered", "Unchanged"]
ACT_PARTS = ["Insisting words only", "Resisting words only", "Both", "Neither"]
TIER_PARTS = {
    "Tier 1, Party badge": "tier_1, Party",
    "Tier 1, overflow badge": "tier_1, overflow",
    "Tier 2, Party badge": "tier_2, Party",
    "Tier 2, overflow badge": "tier_2, overflow",
}
# Themes for the agenda items outside the four texts, by words in the Bulletin's item heading.
# The first theme whose word is in the heading wins, so "Adaptation Fund" is finance and the
# funding of Article 6.2 is Article 6. The Bulletin's own section names cannot be used: they
# change between issues ("Technical Negotiations" holds items of every theme).
THEMES = [
    ("Article 6 (carbon markets)", ("article 6",)),
    ("Loss and damage", ("loss and damage", "warsaw international mechanism", "santiago")),
    ("Finance", ("fund", "financ", "gcf", "gef")),
    ("Technology", ("technology", "ctc", "poznan")),
    ("Adaptation", ("adaptation", "nap", "ldc")),
    (
        "Science, review and NDCs",
        ("research", "periodic review", "stocktake", "gst", "ndc", "data interface"),
    ),
    (
        "Process and procedure",
        ("presidency", "agenda", "decision-making", "rules of procedure", "unfccc process"),
    ),
]
NO_ITEM = "Plenary statements (no item heading)"
OTHER_THEME = "Other items"
WHAT = {"unit": "Text units", "bracket": "Bracketed passages", "option": "Options"}


# ---------------------------------------------------------------- small helpers


def name(actor: str) -> str:
    """An actor as the reader sees it: ``group: EU`` becomes ``EU (group)``."""
    for prefix, word in (("group: ", "group"), ("observer: ", "observers")):
        if actor.startswith(prefix):
            rest = actor[len(prefix) :]
            if rest.endswith(" (not an approved list)"):
                return f"{rest[: -len(' (not an approved list)')]} ({word}, list not approved)"
            return f"{rest} ({word})"
    return SHORT.get(actor, actor)


def text_name(chain: str) -> str:
    first = enb.TEXTS[str(chain)][0]
    return first[0].upper() + first[1:]


def daily(sent: pd.DataFrame) -> pd.DataFrame:
    """The daily issues only: the summary issue retells the same days."""
    return sent[sent["day_reported"] != ""]


def naming(sent: pd.DataFrame, actors: set[str]) -> pd.DataFrame:
    """Sentences that name at least one of ``actors`` in capitals."""
    return sent[sent["actors"].map(lambda v: bool(actors & set(enb._split(v))))]


def _share(table: pd.DataFrame, start: str) -> float:
    return float(table.loc[table["category"].str.startswith(start), "value"].iloc[0])


def _pairs(counts: dict[str, float]) -> pd.DataFrame:
    return pd.DataFrame({"category": list(counts), "value": list(counts.values())})


# ---------------------------------------------------------------- the tables behind the charts


def text_changes(changes: pd.DataFrame) -> pd.DataFrame:
    """For each text with energy wording: how many units were added, removed, reworded, moved or
    left alone, over all its version steps."""
    rows = changes[changes["chain"].astype(str).isin(enb.TEXTS)].copy()
    rows["text"] = rows["chain"].astype(str).map(text_name)
    rows["kind"] = rows["change"].map(KINDS)
    table = rows.groupby(["text", "kind"]).size().unstack(fill_value=0)
    table = table.reindex(columns=KIND_ORDER, fill_value=0)
    return table.loc[[text_name(c) for c in enb.TEXTS if text_name(c) in table.index]]


def shift_counts(shifts: pd.DataFrame) -> dict[str, int]:
    """Changed units the word lists flag, by direction. One unit can be in a wording row and a
    timing row."""
    return {
        "Possibly weaker wording": int((shifts["candidate"] == "weaker").sum()),
        "Possibly stronger wording": int((shifts["candidate"] == "stronger").sum()),
        "Words of both kinds": int((shifts["candidate"] == "mixed").sum()),
        "Possibly later timing": int((shifts["timing"] == "later").sum()),
        "Possibly earlier timing": int((shifts["timing"] == "earlier").sum()),
    }


def lasting(table: pd.DataFrame) -> pd.DataFrame:
    """Share still in the text after the next version (first step of the survival table), for
    energy and other units, brackets and options."""
    first = table[table["step"] == 1]
    out = []
    for what, label in WHAT.items():
        for group, word in (("energy", "energy wording"), ("other", "all other")):
            row = first[(first["what"] == what) & (first["group"] == group)]
            if len(row):
                watched = int(row["under_watch"].iloc[0])
                out.append(
                    {
                        "category": f"{label}, {word} ({watched:,})",
                        "value": float(row["share_lasting_beyond"].iloc[0]),
                    }
                )
    return pd.DataFrame(out)


def speakers(actors: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    top = actors.sort_values("sentences", ascending=False).head(n)
    return pd.DataFrame({"category": top["actor"].map(name), "value": top["sentences"]})


def act_part(rec: dict) -> str:
    """Which word lists a sentence hits: insisting, resisting (oppose or delay lists), both or
    neither. It says which words are there, not which side the speaker is on."""
    push = bool(rec["insist"])
    resist = bool(rec["oppose"]) or bool(rec["delay"])
    return ACT_PARTS[0 if push and not resist else 1 if resist and not push else 2 if push else 3]


def _acts_by_actor(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per actor named, one column per act part. A sentence naming two counts for both."""
    tally: dict[str, dict[str, int]] = {}
    for rec in rows.to_dict("records"):
        for actor in enb._split(rec["actors"]):
            counts = tally.setdefault(name(actor), dict.fromkeys(ACT_PARTS, 0))
            counts[act_part(rec)] += 1
    table = pd.DataFrame.from_dict(tally, orient="index").reindex(columns=ACT_PARTS, fill_value=0)
    return table.loc[table.sum(axis=1).sort_values(ascending=False, kind="stable").index]


def acts_on_texts(sent: pd.DataFrame, n: int = 12) -> pd.DataFrame:
    """Sentences in the daily issues under a heading of one of the texts, per actor named, split
    by the word lists they hit."""
    rows = daily(sent)
    return _acts_by_actor(rows[(rows["text_in_heading"] != "") & (rows["actors"] != "")]).head(n)


def acts_on_energy(sent: pd.DataFrame) -> pd.DataFrame:
    """Sentences in the daily issues that name a speaker and hold a renewables or fossil term,
    per actor named, split by the word lists they hit. The direction (for or against a measure)
    is not in it: "stressed" is an insisting word whether the speaker wants a target or not."""
    rows = daily(sent)
    return _acts_by_actor(rows[(rows["topic"] != "") & (rows["actors"] != "")])


def theme(item: str) -> str:
    """The theme of an agenda item, from words in the Bulletin's heading for it."""
    low = str(item).lower()
    if not low.strip():
        return NO_ITEM
    for label, words in THEMES:
        if any(w in low for w in words):
            return label
    return OTHER_THEME


def other_items(rows: pd.DataFrame) -> pd.DataFrame:
    """The sentences not under a heading of one of the texts: theme, item heading as printed,
    sentences, and how many hold an insisting or a resisting word."""
    rest = rows[rows["text_in_heading"] == ""]
    out = pd.DataFrame(
        {
            "theme": rest["item"].map(theme),
            "item": rest["item"],
            "sentences": 1,
            "with_insisting_word": (rest["insist"] != "").astype(int),
            "with_resisting_word": ((rest["oppose"] != "") | (rest["delay"] != "")).astype(int),
        }
    )
    out = out.groupby(["theme", "item"], as_index=False).sum()
    return out.sort_values(["theme", "sentences"], ascending=[True, False], kind="stable")


def by_theme(rows: pd.DataFrame, more_than: int = 5) -> pd.DataFrame:
    """The sentences not under a heading of one of the texts, by theme and act part. A theme is
    drawn only with more than ``more_than`` sentences; smaller ones are folded into the last
    row, "Other items"."""
    rest = rows[rows["text_in_heading"] == ""]
    tally: dict[str, dict[str, int]] = {}
    for rec in rest.to_dict("records"):
        counts = tally.setdefault(theme(rec["item"]), dict.fromkeys(ACT_PARTS, 0))
        counts[act_part(rec)] += 1
    table = pd.DataFrame.from_dict(tally, orient="index").reindex(columns=ACT_PARTS, fill_value=0)
    small = [t for t in table.index if table.loc[t].sum() <= more_than or t == OTHER_THEME]
    big = table.drop(index=small)
    big = big.loc[big.sum(axis=1).sort_values(ascending=False, kind="stable").index]
    if small:
        big.loc[OTHER_THEME] = table.loc[small].sum()
    return big.astype(int)


def speaker_delegations(actors: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """The most-reported speakers beside the part one count of delegates with documented fossil
    links in their delegation (a group: the sum over its members). Actors without a delegation
    table (observers, groups whose list is not approved) keep empty cells."""
    top = actors.sort_values("sentences", ascending=False).head(n)
    out = pd.DataFrame(
        {
            "speaker": top["actor"].map(name),
            "sentences": top["sentences"],
            "delegations_summed": top["delegation: members"].fillna(1).astype(int),
        }
    )
    for label, column in TIER_PARTS.items():
        out[label] = top[f"delegation: {column}"]
    out["tier 1 and 2, documented"] = top["delegation: tier_1_and_2_documented"]
    out.loc[top["delegation: tier_1_and_2_documented"].isna(), "delegations_summed"] = 0
    return out.reset_index(drop=True)


def quotes(rows: pd.DataFrame, sources: pd.DataFrame) -> pd.DataFrame:
    """Exact sentences with where they stand: issue, day reported, page, agenda item."""
    issue = sources.set_index("file")
    out = pd.DataFrame(
        {
            "issue": rows["file"].map(issue["issue"]),
            "day_reported": rows["day_reported"],
            "page": rows["page"],
            "item": rows["item"],
            "named": rows["actors"].map(lambda v: "; ".join(name(a) for a in enb._split(v))),
            "topic": rows["topic"],
            "resisting_words": (rows["oppose"] + "; " + rows["delay"]).str.strip("; "),
            "insisting_words": rows["insist"],
            "sentence": rows["text"],
            "file": rows["file"],
            "file_saved": rows["file"].map(issue["saved"]),
        }
    )
    return out.reset_index(drop=True)


def by_day(rows: pd.DataFrame, days: list[str]) -> pd.DataFrame:
    counts = rows["day_reported"].value_counts()
    label = {d: f"{int(d[8:])} November" for d in days}
    return _pairs({label[d]: int(counts.get(d, 0)) for d in days})


def by_text(rows: pd.DataFrame) -> pd.DataFrame:
    """Sentences by the text their heading names; a heading naming two texts counts for both."""
    counts = {text_name(c): 0 for c in enb.TEXTS}
    other = 0
    for value in rows["text_in_heading"]:
        chains = enb._split(value)
        other += not chains
        for chain in chains:
            counts[text_name(chain)] += 1
    counts["Other agenda items"] = other
    return _pairs(counts)


def named_with(rows: pd.DataFrame, own: set[str], n: int = 10) -> pd.DataFrame:
    """Who else is named in the same sentence. Being named together is not agreeing: "opposed
    by" and "supported by" both put two names in one sentence."""
    tally: dict[str, int] = {}
    for value in rows["actors"]:
        for actor in enb._split(value):
            if actor not in own:
                tally[name(actor)] = tally.get(name(actor), 0) + 1
    top = sorted(tally.items(), key=lambda kv: -kv[1])[:n]
    return _pairs(dict(top))


def eu_badges(eu: pd.DataFrame) -> pd.DataFrame:
    table = eu.set_index("delegation")[["badges, Party", "badges, Party overflow"]]
    table.columns = ["Party badge", "Party overflow badge"]
    return table.loc[table.sum(axis=1).sort_values(ascending=False, kind="stable").index]


def eu_fossil(eu: pd.DataFrame) -> pd.DataFrame:
    table = eu.set_index("delegation")[list(TIER_PARTS.values())]
    table.columns = list(TIER_PARTS)
    table = table[table.sum(axis=1) > 0]
    return table.loc[table.sum(axis=1).sort_values(ascending=False, kind="stable").index]


# ---------------------------------------------------------------- writing


def _table_md(df: pd.DataFrame) -> str:
    def cell(v: object) -> str:
        if isinstance(v, float):
            v = "" if pd.isna(v) else int(v) if v == int(v) else round(v, 3)
        return str(v).replace("|", "/").replace("\n", " ")

    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    rule = "|" + "---|" * len(df.columns)
    body = ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, rule, *body])


def _quote_md(q: pd.DataFrame) -> str:
    if q.empty:
        return "_None found._"
    lines = []
    for r in q.to_dict("records"):
        where = f"{r['issue']}, reporting {r['day_reported']}, page {r['page']}"
        if r["item"]:
            where += f", under “{r['item']}”"
        lines.append(f"- “{r['sentence']}” ({where}; named in capitals: {r['named']})")
    return "\n".join(lines)


class _Folder:
    """One report folder: saves charts and tables and keeps the numbers the text prints."""

    def __init__(self, root: Path):
        self.root = root
        self.numbers: dict[str, object] = {}
        (root / "charts").mkdir(parents=True, exist_ok=True)
        (root / "tables").mkdir(parents=True, exist_ok=True)

    def chart(self, fig, stem: str) -> str:
        charts.save(fig, self.root / "charts" / stem)
        return f"![{stem}](charts/{stem}.png)"

    def table(self, df: pd.DataFrame, stem: str, index: bool = False) -> None:
        df.to_csv(self.root / "tables" / f"{stem}.csv", index=index)

    def n(self, key: str, value: object) -> object:
        self.numbers[key] = value
        return value

    def close(self, text: str) -> None:
        pd.DataFrame(self.numbers.items(), columns=["number", "value"]).to_csv(
            self.root / "tables" / "numbers.csv", index=False
        )
        (self.root / "report.md").write_text(text.strip() + "\n", encoding="utf-8")


CODING_COLUMNS = [
    "policy_issue",
    "position",
    "specific_demand",
    "strength",
    "coder",
    "coder_confidence",
    "note",
]
POSITIONS = (
    "support, opposition, qualification, reservation, amendment, alternative framing, "
    "procedural intervention, ambiguous"
)


def to_code(q: pd.DataFrame) -> pd.DataFrame:
    """The quoted sentences with empty columns for a person to code. Nothing is filled in by
    code or by a model: the position list is a proposal, not an approved codebook."""
    return q.assign(**dict.fromkeys(CODING_COLUMNS, ""))


def unreported_steps(steps: pd.DataFrame) -> pd.DataFrame:
    """Version steps with no Bulletin sentence reported between their two dates."""
    return steps[steps["sentences_reported"] == 0]


def _ladder(steps: pd.DataFrame, energy_sentences: int) -> str:
    dark = unreported_steps(steps)
    return f"""## How far the evidence reaches

Six kinds of claim, from weakest to strongest, and where this work stands on each. Being on a
delegation and having a link to a fossil fuel business is not lobbying; "fossil-linked delegates"
is the term used, not "lobbyists".

| Level | Claim | What is held | Reached |
|---|---|---|---|
| 1 | Presence: a fossil-linked organisation or delegate is on a delegation | part one delegate table | yes |
| 2 | Representation: the delegate's link to the business is documented | part one, tier 1 and tier 2 (documented) | yes |
| 3 | Position: the Party or group states a position on the matter | {energy_sentences} energy sentences naming a speaker, found by word lists, not coded | not yet |
| 4 | Participation: a documented delegate took part in the talks on the provision | nothing: the Bulletin never names a delegate | no |
| 5 | Correspondence: a position is followed by a matching change in the text | {len(steps)} version steps; {len(dark)} have no daily report between their dates | no |
| 6 | Influence: a documented mechanism ties the intervention to the change | nothing | no |

The three layers (who is on a delegation, what Parties say, what happens to the text) are set
side by side here. They are not a chain of cause and effect: a text can also weaken because of
producer countries' own positions, development or energy security concerns, disputes over
finance, or a compromise by the Presidency. None of these has been tested.

**Steps that cannot be observed.** For {len(dark)} of the {len(steps)} steps between two versions
of a text the Bulletin's daily issues report nothing (they end on 19 November). What happened in
those steps is unknown, not inferred.
"""


def _limits() -> str:
    return """## What this cannot show yet

- **Who did what.** The Bulletin names delegations and groups, never a delegate. A capital-letter
  name and a word in one sentence do not prove the act: "opposed by" puts both sides in one
  sentence, and "they" is not traced back to a name.
- **Why a text changed.** The daily issues end on 19 November; most saved versions of the texts
  are dated 19 to 22 November. For the last steps there is no daily report to set beside them.
- **Direction.** "Weaker", "stronger", "later" come from fixed word lists. No change has been
  read and marked by a person.
- **Influence of any delegate.** The delegate counts describe who was in a delegation, not who
  spoke or what they wanted. Nothing here links a fossil-linked delegate to a change of text.
- **Absence.** A delegation not named in the Bulletin was not reported, which is not the same as
  silent."""


UNIT_PARTS = {
    "energy units, removed": "Removed",
    "energy units, added": "Added",
    "energy units, modified": "Reworded",
    "energy units, kept as they were": "Kept as they were",
}
SHARE = "fossil-linked %, both badges"


def _day(value: str) -> str:
    return f"{int(str(value)[8:10])} {date.fromisoformat(str(value)).strftime('%b')}"


def step_label(rec: dict) -> str:
    return f"{text_name(rec['chain'])}, {_day(rec['from_date'])} to {_day(rec['to_date'])}"


def _clip(value: str, n: int = 320) -> str:
    """At most ``n`` characters of a unit, whole words, around its first energy term."""
    value = " ".join(str(value).split())
    if len(value) <= n:
        return value
    low = value.lower()
    hits = [low.find(t) for t in (*wording.RENEWABLES, *wording.FOSSIL) if t in low]
    start = max(0, min(hits, default=0) - n // 2)
    end = min(len(value), start + n)
    cut = value[start:end]
    if start:
        cut = "[…] " + cut.split(" ", 1)[-1]
    if end < len(value):
        cut = cut.rsplit(" ", 1)[0] + " […]"
    return cut


def _label(value: str) -> str:
    return f" (paragraph {value})" if value else ""


def episode_tables(
    tables: dict[str, pd.DataFrame],
    badges: pd.DataFrame,
    energy: pd.DataFrame,
    members: dict[str, list[str]],
) -> dict[str, pd.DataFrame]:
    """The four episode tables, from the earlier steps' tables and part one's delegations."""
    steps = tables["steps"]
    units = episodes.energy_units(tables["changes"], steps)
    said = episodes.step_sentences(tables["passages"], steps)
    sizes = episodes.delegation_sizes(badges, energy, members)
    return {
        "episode_units": units,
        "episode_sentences": said,
        "episode_speakers": episodes.speakers(said, sizes),
        "episodes": episodes.summary(units, steps, said),
    }


def _unit_md(units: pd.DataFrame) -> str:
    lines = []
    for r in units.to_dict("records"):
        if r["change"] == "removed":
            lines.append(f"- **Removed**{_label(r['from_label'])}: “{_clip(r['from_text'])}”")
        elif r["change"] == "added":
            lines.append(f"- **Added**{_label(r['to_label'])}: “{_clip(r['to_text'])}”")
        else:
            out, into = (
                _clip(r[k].replace(" | ", " … ")) for k in ("words_removed", "words_added")
            )
            lines.append(
                f"- **Reworded**{_label(r['from_label'])}: “{_clip(r['to_text'])}” Words taken "
                f"out: “{out}”. Words put in: “{into}”."
            )
    return "\n".join(lines)


def _episodes(
    f: _Folder, tables: dict[str, pd.DataFrame], number: int, own: set[str] | None = None
) -> str:
    """The episodes section. ``own`` (the EU report) limits the sentences printed to those
    naming one of these speakers; the tables and the speakers' figures stay whole."""
    summary, units = tables["episodes"], tables["episode_units"]
    said, who = tables["episode_sentences"], tables["episode_speakers"]
    sources = tables["sources"]

    sheet = quotes(said, sources)
    for col in ("chain", "from_symbol", "to_symbol", *episodes.SENTENCE_MARKS):
        sheet[col] = said[col].to_numpy()
    f.table(summary, "episodes")
    f.table(units, "episode-units")
    f.table(sheet, "episode-sentences")
    f.table(who.assign(speaker=who["speaker"].map(name)), "episode-speakers")

    found = summary[summary["episode"]]
    seen = found[found["sentences naming a speaker"] > 0]
    drawn = summary[summary["energy units"] > 0]
    parts = drawn.rename(columns=UNIT_PARTS)[list(UNIT_PARTS.values())]
    parts.index = [step_label(r) for r in drawn.to_dict("records")]
    changed = int(parts[["Removed", "Added", "Reworded"]].sum().sum())
    c1 = f.chart(
        charts.stacked_bar(
            parts,
            f"Energy wording changed in {f.n('episodes', len(found))} of the "
            f"{f.n('version steps', len(summary))} version steps; the Bulletin reports the room "
            f"in {f.n('episodes with a daily report', len(seen))} of them",
            TEXT_SOURCE,
            order=list(UNIT_PARTS.values()),
            share=False,
            x_label="Text units with a renewables or fossil term",
        ),
        f"{number}-energy-units-by-step",
    )
    f.n("energy units changed in a step", changed)

    in_episode = who.merge(found[episodes.STEP], on=episodes.STEP)
    people = in_episode.drop_duplicates("speaker")
    known = people[people[SHARE].notna()]
    unknown = sorted(name(a) for a in people[people[SHARE].isna()]["speaker"])
    chart2 = ""
    if len(known):
        shares = {name(r["speaker"]): r[SHARE] / 100 for r in known.to_dict("records")}
        top = max(shares, key=shares.get)
        c2 = f.chart(
            charts.bar_chart(
                shares,
                f"Among the {len(shares)} speakers reported in the episodes, {top} has the "
                f"largest share of delegates with a documented fossil link "
                f"({shares[top]:.1%})",
                TIER_SOURCE + " Party and overflow badges together. Groups overlap: do not add.",
                share=True,
                highlight="EU (group)" if own else None,
                x_label="Delegates with a documented tier 1 or tier 2 link",
            ),
            f"{number}-fossil-linked-share-of-episode-speakers",
        )
        chart2 = f"""{c2}

A share says who sat in a delegation. It does not say that these delegates were in the room, what
they did there, or that the delegation spoke for them. No figure, because no delegation table is
held (unknown, not zero): {", ".join(unknown) or "none"}.
"""

    overview = summary.assign(step=[step_label(r) for r in summary.to_dict("records")])
    overview = overview[
        ["step", *UNIT_PARTS, "sentences naming a speaker", "speakers named", "daily report"]
    ].rename(columns={k: v.lower() for k, v in UNIT_PARTS.items()})

    own_names = {name(a) for a in own or ()}
    touched = int((units[episodes.TOUCHED] == "yes").sum())
    f.n("energy units where the change touched an energy term", touched)
    blocks = []
    for rec in found.to_dict("records"):
        key = (rec["chain"], rec["from_symbol"], rec["to_symbol"])
        mine = units[(units[episodes.STEP] == key).all(axis=1)]
        mine = mine[mine["change"].isin(episodes.CHANGED) & (mine[episodes.TOUCHED] == "yes")]
        rows = sheet[(sheet[episodes.STEP] == key).all(axis=1)]
        team = who[(who[episodes.STEP] == key).all(axis=1)]
        block = f"""### {step_label(rec)}

Versions `{rec["from_symbol"]}` and `{rec["to_symbol"]}`. Units where the change touched an energy
term:

{_unit_md(mine)}
"""
        if rows.empty:
            block += """
**In the room: not observed.** No daily Bulletin issue held reports this text between the two
dates. Who asked for the change cannot be said from what is held.
"""
        else:
            cols = ["speaker", "sentences", "delegations", SHARE]
            shown = team.assign(speaker=team["speaker"].map(name))[cols]
            marked = rows[(rows["topic"] != "") | (rows["resisting_words"] != "")]
            if own:
                marked = rows[rows["named"].map(lambda v: bool(set(v.split("; ")) & own_names))]
                which = "that name the EU or a member state"
            else:
                which = "with an energy term or a resisting word"
            block += f"""
**In the room.** The Bulletin has {len(rows)} sentences naming a speaker under this text's heading
between the two dates. Speakers, with the share of their delegates who have a documented fossil
link (empty: no delegation table):

{_table_md(shown)}

The {len(marked)} of those sentences {which}, word for word (all {len(rows)} are in
`tables/episode-sentences.csv`):

{_quote_md(marked)}
"""
        blocks.append(block)

    return f"""
## {number}. Episodes: energy wording, the room, and the delegations

An episode is one step between two versions of a text in which a unit with a renewables or fossil
term was removed or added, or reworded in words that hold such a term. For each, three things are set side by side: what happened to
the wording, what the Bulletin reports from the room between the two dates, and how many delegates
with a documented fossil link sat in the delegations of the speakers reported. This is the only
place in the report where the three meet.

{c1}

{_table_md(overview)}

Of the {changed} units that changed, {touched} were removed, added, or reworded in words that
themselves hold an energy term. In the rest the unit holds an energy term but the rewording was
elsewhere in it (spelling, numbering, other clauses); those are in `tables/episode-units.csv` and
are not shown below.

{chr(10).join(blocks)}
### The delegations of the speakers reported in the episodes

{chart2}
### What the episodes can and cannot carry

- **Who was for and who against is not decided here.** `tables/episode-sentences.csv` has an empty
  column for each sentence (for / against / neither / unclear on the energy wording) and
  `tables/episode-units.csv` one for each unit (is it about an energy measure at all). Until a
  person fills them, the sentences above are reading material, not a count of sides.
- **Timing is not cause.** A sentence reported between two versions shows that a position was
  voiced before the text changed. It does not show that the text changed because of it: the
  co-facilitators, a huddle, a compromise elsewhere or the Presidency may have made the change.
- **Days overlap.** A day on which a version came out belongs to the step before it and the step
  after it, so one sentence can stand in two steps.
- **The word lists find the units.** A unit counts as energy wording when it holds a renewables or
  fossil term. A unit on the same subject without such a term is missed, and a hit can be off the
  subject ("renewable for a further five years"). A unit can be long (a whole annex), so
  "removed" can mean a long passage in which the energy term is one line; the quotes above show
  the words around the first energy term and the full text is in `tables/episode-units.csv`.
- **The alignment of versions has not passed its eye check.** A unit shown as removed and another
  as added may be one passage that moved.
- **Composition is not conduct.** The delegation figures are those of part one, per delegation.
  A group's figure is the sum over its members on the approved list; a Party in two groups is in
  both.
"""


def general(tables: dict[str, pd.DataFrame], root: Path, made: str) -> dict:
    f = _Folder(root)
    sent, actors, sources = tables["passages"], tables["actors"], tables["sources"]
    days = daily(sent)
    named = days[days["actors"] != ""]

    changed = text_changes(tables["changes"])
    f.table(changed, "text-changes", index=True)
    removed, added = int(changed["Removed"].sum()), int(changed["Added"].sum())
    c1 = f.chart(
        charts.stacked_bar(
            changed,
            f"Across the {len(changed)} texts with energy wording, {removed:,} units were removed "
            f"and {added:,} added between versions",
            TEXT_SOURCE,
            order=KIND_ORDER,
            share=False,
            x_label="Text units (paragraphs, sub-paragraphs, options), all version steps",
        ),
        "1-text-changes",
    )

    shifts = tables["shifts"]
    counts = shift_counts(shifts)
    energy = shifts[shifts["topic"] != ""]
    f.table(
        energy[["chain", "from_symbol", "to_symbol", "change", "topic", "candidate", "timing"]],
        "energy-units-changed",
    )
    c2 = f.chart(
        charts.bar_chart(
            _pairs(counts),
            f"The word lists flag {counts['Possibly weaker wording']} changes as possibly weaker "
            f"and {counts['Possibly stronger wording']} as possibly stronger; none is reviewed yet",
            TEXT_SOURCE + " All texts compared, not only energy.",
            sort=False,
            x_label="Changed text units flagged",
        ),
        "2-wording-candidates",
    )

    last = lasting(tables["survival"])
    c3 = f.chart(
        charts.bar_chart(
            last,
            f"{_share(last, 'Text units, all other'):.0%} of text units outlast the next "
            f"version, against {_share(last, 'Bracketed passages, all other'):.0%} of "
            "bracketed passages",
            TEXT_SOURCE + " Kaplan-Meier estimate at the first version step. In brackets: "
            "how many were followed. Energy groups are small.",
            share=True,
            sort=False,
            x_label="Share still in the text after the next version",
        ),
        "3-survival-first-step",
    )
    f.table(tables["survival"], "survival-table")

    top = speakers(actors)
    first = top.iloc[0]
    c4 = f.chart(
        charts.bar_chart(
            top,
            f"{first['category']} is the most-reported speaker, named in "
            f"{int(first['value'])} sentences",
            ENB_SOURCE,
            x_label="Sentences naming the speaker in capitals",
        ),
        "4-speakers",
    )
    f.table(actors.assign(actor=actors["actor"].map(name)), "speakers-all")

    acts = acts_on_texts(sent)
    on_texts = named[named["text_in_heading"] != ""]
    resist = int(((on_texts["oppose"] != "") | (on_texts["delay"] != "")).sum())
    insist = int((on_texts["insist"] != "").sum())
    c5 = f.chart(
        charts.stacked_bar(
            acts,
            f"On the {len(enb.TEXTS)} texts, {insist} reported sentences hold an insisting word "
            f"and {resist} a resisting word",
            ENB_SOURCE + " A resisting word also appears when a speaker is the one opposed.",
            order=ACT_PARTS,
            share=False,
            x_label="Sentences under a heading of one of the texts",
        ),
        "5-push-and-resistance",
    )

    energy_named = named[named["topic"] != ""]
    q = quotes(energy_named, sources)
    on_energy = acts_on_energy(sent)
    energy_resist = int(((energy_named["oppose"] != "") | (energy_named["delay"] != "")).sum())
    energy_insist = int((energy_named["insist"] != "").sum())
    c7 = f.chart(
        charts.stacked_bar(
            on_energy,
            f"Of {len(energy_named)} energy sentences naming a speaker, {energy_insist} hold an "
            f"insisting word and {energy_resist} a resisting word",
            ENB_SOURCE + " The words do not say which side a speaker is on; read the sentences.",
            order=ACT_PARTS,
            share=False,
            x_label="Sentences with a renewables or fossil term",
        ),
        "7-energy-sentences-by-speaker",
    )
    f.table(q, "energy-sentences")
    f.table(to_code(q), "energy-sentences-to-code")
    flagged = on_texts[(on_texts["oppose"] != "") | (on_texts["delay"] != "")]
    f.table(quotes(flagged, sources), "resisting-sentences-on-the-texts")

    deleg = speaker_delegations(actors)
    f.table(deleg, "speakers-and-delegations")
    drawn = deleg[deleg["delegations_summed"] > 0].set_index("speaker")[list(TIER_PARTS)]
    c6 = f.chart(
        charts.stacked_bar(
            drawn,
            f"Delegates with documented fossil links sit in the delegations of "
            f"{int((drawn.sum(axis=1) > 0).sum())} of the {len(drawn)} leading speakers that have "
            "a delegation table",
            TIER_SOURCE + " A group is the sum over its member delegations. Shows who was in "
            "the delegation, not who spoke.",
            order=list(TIER_PARTS),
            share=False,
            x_label="Delegates, tier 1 and tier 2 (documented)",
        ),
        "6-speakers-and-delegations",
    )
    left_out = ", ".join(deleg.loc[deleg["delegations_summed"] == 0, "speaker"]) or "none"

    steps = tables["steps"]
    step_cols = ["text", "from_date", "to_date", "sentences_reported", "with_an_actor"]
    step_cols += ["oppose", "insist", "energy_sentences"]
    f.table(steps, "text-steps")

    text = f"""
# Proceedings and delegates, COP31: what the first run shows

Made {made} by `ti.studies.unfccc_proceedings report`. {STATUS}

## 1. What was compared

{f.n("text units compared", len(tables["changes"])):,} text units in
{f.n("chains of versions", tables["changes"]["chain"].nunique())} chains of versions (one chain is
one negotiating text followed from draft to draft). After "tripling" was narrowed to renewables,
{f.n("texts with energy wording", len(enb.TEXTS))} texts hold wording on renewables or fossil fuels:
{", ".join(text_name(c) for c in enb.TEXTS)}.
{f.n("changed units with energy wording", len(energy))} changed units hold such wording.

{c1}

## 2. Changes of wording the word lists flag

Among {f.n("changed units flagged by a word list", len(shifts)):,} flagged units,
{f.n("possibly weaker", counts["Possibly weaker wording"])} look weaker (for example a stronger verb
replaced by a softer one), {f.n("possibly stronger", counts["Possibly stronger wording"])} stronger,
{f.n("possibly later", counts["Possibly later timing"])} later and
{f.n("possibly earlier", counts["Possibly earlier timing"])} earlier. Of the units with energy
wording, the lists flag {f.n("energy units flagged weaker", int((energy["candidate"] == "weaker").sum()))}
as weaker and {f.n("energy units flagged stronger", int((energy["candidate"] == "stronger").sum()))}
as stronger: most energy units were removed or rewritten outright, which a word ladder does not
grade. Each row is on the sheet `data/processed/proceedings/wording-shifts.xlsx`, waiting for marks.

{c2}

## 3. What survives from one version to the next

{c3}

The energy groups are small ({f.n("energy units followed", int(tables["survival"].query("what == 'unit' and group == 'energy' and step == 1")["under_watch"].sum()))}
units, {f.n("energy brackets followed", int(tables["survival"].query("what == 'bracket' and group == 'energy' and step == 1")["under_watch"].sum()))}
brackets), so the difference from other wording is not a result.

## 4. Who the Bulletin reports

The ten daily issues hold {f.n("sentences, daily issues", len(days)):,} sentences;
{f.n("sentences naming a speaker", len(named)):,} name a delegation, group or observer
constituency in capitals, {f.n("speakers named", len(actors))} different ones.

{c4}

## 5. Insisting and resisting on the {len(enb.TEXTS)} texts

{f.n("sentences on the texts naming a speaker", len(on_texts))} sentences naming a speaker stand
under a heading of one of the texts. {f.n("with an insisting word", insist)} hold an insisting word
(called for, urged, stressed), {f.n("with a resisting word", resist)} a resisting word (opposed,
rejected, red line), and {f.n("with a delaying word", int((on_texts["delay"] != "").sum()))} a
delaying word (postpone, defer). So postponing, as the Bulletin words it, does not show up; the
resistance reported is open opposition. The sentences are in
`tables/resisting-sentences-on-the-texts.csv`.

{c5}

## 6. Energy sentences that name a speaker

{f.n("energy sentences naming a speaker, daily issues", len(energy_named))} sentences in the daily
issues name a speaker and hold a renewables or fossil term. All of them, exactly as printed. The
word lists also catch sentences that are not about energy measures ("solar geoengineering",
"phase out unilateral trade measures"); that is why each needs a person's mark.

{c7}

The chart counts words, not sides. {f.n("energy sentences with an insisting word", energy_insist)}
sentences hold an insisting word and {f.n("energy sentences with a resisting word", energy_resist)}
a resisting word, but an insisting word is also there when a speaker stresses that a target goes
too far. Whether a sentence is for or against a renewables or fossil fuel measure has not been
coded: that needs a rule in the codebook and a person's mark. `tables/energy-sentences-to-code.csv`
holds the sentences with empty columns for that (policy issue, position, specific demand,
strength, coder, confidence). A proposed list of positions, not approved: {POSITIONS}. All the
sentences, exactly as printed:

{_quote_md(q)}

The files were saved by hand on {sources["saved"].min()}; the issues print no web address.

## 7. The leading speakers and their delegations

{c6}

{_table_md(deleg[["speaker", "sentences", "delegations_summed", "tier 1 and 2, documented"]])}

Groups overlap: a country can sit in the G-77 and China, the African Group and the LDCs at once,
and its delegates are counted in each. The rows must not be added together, and a large group has
a large count because it has many delegations, not because its share is high.

Not drawn, because there is no delegation table for them: {left_out}.

## 8. The texts step by step

Sentences reported between the dates of two versions of a text:

{_table_md(steps[step_cols])}

{_episodes(f, tables, 9)}
{_ladder(steps, len(energy_named))}
{_limits()}

## Files

- Charts with the numbers drawn: `charts/` (PNG, SVG, CSV of each).
- Tables: `tables/` ({", ".join(sorted(p.name for p in (root / "tables").glob("*.csv")))}, numbers.csv).
- Sheets waiting for a person's marks: `data/processed/proceedings/eye-check-all.xlsx`,
  `wording-shifts.xlsx`, `enb-flags.xlsx`.
"""
    f.close(text)
    return {"report": str(root / "report.md"), "numbers": len(f.numbers)}


def eu_report(tables: dict[str, pd.DataFrame], root: Path, made: str) -> dict:
    f = _Folder(root)
    sent, actors, sources, eu = (tables[k] for k in ("passages", "actors", "sources", "eu"))
    own = set(eu["delegation"]) | {EU_GROUP}
    days = daily(sent)
    rows = naming(days, own)
    members_named = sorted(
        {a for v in rows["actors"] for a in enb._split(v) if a in own and a != EU_GROUP}
    )
    summary_members = sorted(
        {
            a
            for v in naming(sent[sent["day_reported"] == ""], own)["actors"]
            for a in enb._split(v)
            if a in own and a != EU_GROUP
        }
    )

    badges = eu_badges(eu)
    f.table(eu, "eu-delegations")
    party, overflow = int(badges["Party badge"].sum()), int(badges["Party overflow badge"].sum())
    c1 = f.chart(
        charts.stacked_bar(
            badges,
            f"The EU and its member states held {party:,} Party badges and {overflow:,} "
            "overflow badges",
            "Source: UNFCCC list of participants, COP31; part one delegate table.",
            order=list(badges.columns),
            share=False,
            x_label="Badges",
        ),
        "1-eu-badges",
    )

    fossil = eu_fossil(eu)
    on_overflow = int(fossil[["Tier 1, overflow badge", "Tier 2, overflow badge"]].sum().sum())
    total = int(fossil.sum().sum())
    c2 = f.chart(
        charts.stacked_bar(
            fossil,
            f"{on_overflow} of the {total} delegates with documented fossil links came on "
            "overflow badges",
            "Source: part one table energy_by_delegation_badge.csv (tier 1 and tier 2, "
            "documented). Delegations with none are not drawn.",
            order=list(TIER_PARTS),
            share=False,
            x_label="Delegates, tier 1 and tier 2 (documented)",
        ),
        "2-eu-fossil-links",
    )

    top = speakers(actors)
    eu_label = name(EU_GROUP)
    rank = int(
        actors["sentences"].rank(ascending=False, method="min")[actors["actor"] == EU_GROUP].iloc[0]
    )
    c3 = f.chart(
        charts.bar_chart(
            top,
            f"The EU is named in {len(rows)} sentences, rank {rank} of {len(actors)} speakers",
            ENB_SOURCE,
            highlight=eu_label,
            x_label="Sentences naming the speaker in capitals",
        ),
        "3-eu-among-speakers",
    )

    all_days = sorted(days["day_reported"].unique())
    c4 = f.chart(
        charts.bar_chart(
            by_day(rows, all_days),
            f"The EU is reported on {rows['day_reported'].nunique()} of the {len(all_days)} days "
            "the Bulletin covers",
            ENB_SOURCE,
            sort=False,
            x_label="Sentences naming the EU, by day reported",
        ),
        "4-eu-by-day",
    )

    texts = by_text(rows)
    on_texts = rows[rows["text_in_heading"] != ""]
    c5 = f.chart(
        charts.bar_chart(
            texts,
            f"{len(on_texts)} of the EU's {len(rows)} reported sentences are on the "
            f"{len(enb.TEXTS)} texts with energy wording",
            ENB_SOURCE,
            sort=False,
            x_label="Sentences naming the EU, by the text the heading names",
        ),
        "5-eu-by-text",
    )

    themes = by_theme(rows)
    items = other_items(rows)
    f.table(items, "eu-other-agenda-items")
    off_texts = len(rows) - len(on_texts)
    c7 = f.chart(
        charts.stacked_bar(
            themes,
            f"The EU's {off_texts} other sentences are mostly on "
            f"{themes.index[0].lower()}, {themes.index[1].lower()} and {themes.index[2].lower()}",
            ENB_SOURCE + " Themes are set from words in the item heading; themes with 5 "
            "sentences or fewer are folded into the last row.",
            order=ACT_PARTS,
            share=False,
            x_label="Sentences naming the EU outside the texts with energy wording",
        ),
        "7-eu-other-agenda-items",
    )
    off_energy = rows[(rows["text_in_heading"] == "") & (rows["topic"] != "")]

    together = named_with(on_texts, own)
    c6 = f.chart(
        charts.bar_chart(
            together,
            f"On the {len(enb.TEXTS)} texts the EU is most often named in one sentence with: "
            f"{together.iloc[0]['category']}",
            ENB_SOURCE + ' Named together is not agreeing: both "supported by" and '
            '"opposed by" count.',
            x_label="Sentences naming both",
        ),
        "6-eu-named-with",
    )

    f.table(quotes(rows, sources), "eu-sentences")
    energy = quotes(rows[rows["topic"] != ""], sources)
    resist_rows = on_texts[(on_texts["oppose"] != "") | (on_texts["delay"] != "")]
    resist = quotes(resist_rows, sources)
    f.table(resist, "eu-resisting-sentences-on-the-texts")
    insist = int((on_texts["insist"] != "").sum())
    subs = eu[(eu["submissions_own_name"] > 0) | (eu["submissions_for_eu"] > 0)]
    with_links = eu[eu["tier_1_and_2_documented"] > 0]

    text = f"""
# The EU and its member states at COP31: delegations and proceedings

Made {made} by `ti.studies.unfccc_proceedings report`. {STATUS}

"EU" here is the European Union and its {f.n("member states", len(eu) - 1)} member states, on Party
and Party overflow badges.

## 1. The delegations

{f.n("Party badges", party):,} Party badges and {f.n("Party overflow badges", overflow):,} overflow
badges across {f.n("delegations", len(eu))} delegations.

{c1}

## 2. Delegates with documented fossil links

{f.n("delegates, tier 1 and 2 documented", total)} delegates in
{f.n("delegations with such a delegate", len(with_links))} of the {len(eu)} delegations have a
documented tier 1 or tier 2 link; {f.n("of them on overflow badges", on_overflow)} came on overflow
badges. These are the part one figures, unchanged.

{c2}

## 3. How much the EU is reported

The Bulletin names the EU in {f.n("sentences naming the EU, daily issues", len(rows))} sentences of
the daily issues, in {f.n("daily issues naming the EU", rows["file"].nunique())} of
{days["file"].nunique()} issues. It speaks as one: member states named as speakers in the daily
issues: {f.n("member states named as speakers, daily issues", len(members_named))}
({", ".join(members_named) or "none"}); in the summary issue: {", ".join(summary_members) or "none"}.
So the Bulletin cannot tell member states apart; only their delegations can be compared.

{c3}

{c4}

## 4. On which texts

{c5}

Of the {f.n("EU sentences on the texts", len(on_texts))} sentences on the texts,
{f.n("with an insisting word", insist)} hold an insisting word and
{f.n("with a resisting word", len(resist_rows))} a resisting word. Read them before counting them:
a resisting word is also there when the EU is the one opposed.

{c6}

The other {f.n("EU sentences outside the texts", off_texts)} sentences, by theme of the agenda
item ({f.n("agenda item headings outside the texts", items["item"].nunique())} headings as the
Bulletin prints them, in `tables/eu-other-agenda-items.csv`). None of these items holds energy
wording in the texts held; {f.n("EU energy sentences outside the texts", len(off_energy))} of
these sentences hold a renewables or fossil term.

{c7}

## 5. What the EU is reported saying on energy

Sentences naming the EU with a renewables or fossil term
({f.n("EU energy sentences, daily issues", len(energy))}), exactly as printed:

{_quote_md(energy)}

Sentences on the texts naming the EU with a resisting word
({len(resist_rows)}; the first {min(len(resist), 8)} shown, all in
`tables/eu-resisting-sentences-on-the-texts.csv`):

{_quote_md(resist.head(8))}

**What this does and does not show.** In what is held, no sentence reports the EU arguing against
a renewables measure or for fossil fuels. That is not a finding that it did not happen: the
Bulletin reports the EU as one voice, reports only part of what is said in the rooms, and says
nothing about who in a delegation shaped a position. The delegates with documented fossil links
in section 2 cannot be tied to any sentence here.

The files were saved by hand on {sources["saved"].min()}; the issues print no web address.

## 6. Written submissions

Delegations with a submission on the portal in their own name or for the EU:
{f.n("delegations with a submission", len(subs))}
({", ".join(subs["delegation"]) or "none"}). EU statements and submissions have not been coded for
position yet.

{_episodes(f, tables, 7, own)}
{_ladder(tables["steps"], int(((days["topic"] != "") & (days["actors"] != "")).sum()))}
{_limits()}
- **Member states.** Everything from the Bulletin in this report is about the EU speaking as a
  group. No sentence can be tied to one member state's delegation.

## Files

- Charts with the numbers drawn: `charts/` (PNG, SVG, CSV of each).
- Tables: `tables/` (eu-delegations.csv, eu-sentences.csv, eu-other-agenda-items.csv,
  eu-resisting-sentences-on-the-texts.csv, numbers.csv).
- The EU group report from part one: `data/output/groups/eu/`.
"""
    f.close(text)
    return {"report": str(root / "report.md"), "numbers": len(f.numbers)}


def run(study: Path) -> dict:
    src = study / "data" / "processed" / "proceedings"
    tables = {
        "changes": pd.read_parquet(src / "changes.parquet"),
        "shifts": pd.read_parquet(src / "wording-shifts.parquet"),
        "survival": pd.read_csv(src / "survival-table.csv"),
        "passages": pd.read_parquet(src / "enb-passages.parquet"),
        "actors": pd.read_csv(src / "enb-actors.csv"),
        "sources": pd.read_csv(src / "enb-sources.csv"),
        "steps": pd.read_csv(src / "enb-text-steps.csv"),
        "eu": pd.read_csv(src / "eu-delegations.csv"),
    }
    lists = group_statements.approved(pd.read_csv(study / groups.OUT))
    members = {g: list(rows["member"]) for g, rows in lists.groupby("group")}
    tables |= episode_tables(
        tables,
        pd.read_csv(study / "data/processed/delegates.csv", usecols=["state", "badge"]),
        pd.read_csv(study / "data/tables/energy_by_delegation_badge.csv"),
        members,
    )
    made = date.today().isoformat()
    out = study / OUT
    return {
        "general": general(tables, out / "general", made),
        "eu": eu_report(tables, out / "eu", made),
        "status": "provisional: unchecked, nothing marked by a person",
    }
