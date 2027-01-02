"""Line each version of a text up with the next and list what changed.

Versions of one text share ``codocMainItemId`` in the index; within it they are ordered by version
number, then publication date. For each consecutive pair, the units of the two versions (paragraphs,
options and unnumbered text; not the bracket rows) are aligned in order:

- identical units are 'unchanged';
- between identical units, a unit is paired with the most similar unit on the other side if they
  are at least ``MATCH`` alike (in order, never crossing), and is 'modified';
- what is left over is paired once more, this time across the order: a removed unit and an added
  unit that are at least ``MATCH`` alike are one unit that changed place. It is 'renumbered' when
  the words are the same and only its number differs, and 'moved' otherwise (a moved unit can also
  have been edited; the changed words are listed as for 'modified');
- the rest is 'removed' (old side) or 'added' (new side).

A 'moved' label is a pairing by likeness, not a finding. Standard wording ("Requests the
secretariat to ...") can pair two different paragraphs, so false moves are counted in the eye
check of version pairs before the label is used in a report.

Output: ``processed/proceedings/changes.parquet``, one row per unit pair,
``processed/proceedings/bracket-fates.parquet``, one row per bracket or option of the older version
(see ``brackets.py``), and ``processed/proceedings/version-chains.csv``, one row per text with how
many versions are held. Each of the three is also written as an .xlsx for readers (header frozen,
filters on; ``ti.tools.readercopy``). All of this is code; no model is involved.
"""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

from ti.tools import readercopy

from . import brackets

MATCH = 0.5
WORD = re.compile(r"\[|\]|[^\s\[\]]+")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def words(text: str) -> list[str]:
    return WORD.findall(text)


def similarity(a: str, b: str) -> float:
    """Share of words two units have in common, in order. Brackets and punctuation are ignored, so
    a paragraph that only lost its brackets still counts as the same paragraph."""
    return SequenceMatcher(
        None, re.findall(r"\w+", a.lower()), re.findall(r"\w+", b.lower()), autojunk=False
    ).ratio()


def word_changes(a: str, b: str) -> tuple[str, str]:
    """(words only in the old text, words only in the new text), runs separated by ' | '."""
    wa, wb = words(a), words(b)
    gone, new = [], []
    for tag, i1, i2, j1, j2 in SequenceMatcher(
        None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False
    ).get_opcodes():
        if tag in ("delete", "replace"):
            gone.append(" ".join(wa[i1:i2]))
        if tag in ("insert", "replace"):
            new.append(" ".join(wb[j1:j2]))
    return " | ".join(gone), " | ".join(new)


def _pair(old: list[str], new: list[str]) -> list[tuple[int | None, int | None, float]]:
    """Best in-order pairing of two short runs of differing units."""
    n, m = len(old), len(new)
    sim = [[similarity(a, b) for b in new] for a in old]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            take = sim[i][j] + best[i + 1][j + 1] if sim[i][j] >= MATCH else -1.0
            best[i][j] = max(take, best[i + 1][j], best[i][j + 1])
    out, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and sim[i][j] >= MATCH and best[i][j] == sim[i][j] + best[i + 1][j + 1]:
            out.append((i, j, sim[i][j]))
            i, j = i + 1, j + 1
        elif i < n and (j == m or best[i][j] == best[i + 1][j]):
            out.append((i, None, 0.0))
            i += 1
        else:
            out.append((None, j, 0.0))
            j += 1
    return out


def align(old: list[dict], new: list[dict]) -> list[dict]:
    """Rows describing how the units of one version map onto the next. Units are dicts with
    'label', 'text', 'n_brackets' and, when they come from ``segment.py``, 'seg' (the unit's number
    in its document, which the rows carry as 'from_seg' and 'to_seg'; 0 where there is none)."""
    a, b = [norm(u["text"]) for u in old], [norm(u["text"]) for u in new]
    rows = []

    def row(change: str, i: int | None, j: int | None, sim: float) -> None:
        o, n = (old[i] if i is not None else None), (new[j] if j is not None else None)
        gone, came = word_changes(o["text"], n["text"]) if change == "modified" else ("", "")
        rows.append(
            {
                "change": change,
                "similarity": round(sim, 3),
                "from_seg": o.get("seg", 0) if o else 0,
                "to_seg": n.get("seg", 0) if n else 0,
                "from_label": o["label"] if o else "",
                "to_label": n["label"] if n else "",
                "from_brackets": o["n_brackets"] if o else 0,
                "to_brackets": n["n_brackets"] if n else 0,
                "words_removed": gone,
                "words_added": came,
                "from_text": o["text"] if o else "",
                "to_text": n["text"] if n else "",
                "_old": i,
                "_new": j,
            }
        )

    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                row("unchanged", i1 + k, j1 + k, 1.0)
            continue
        for i, j, sim in _pair([o["text"] for o in old[i1:i2]], [n["text"] for n in new[j1:j2]]):
            if i is not None and j is not None:
                row("modified", i1 + i, j1 + j, sim)
            elif i is not None:
                row("removed", i1 + i, None, 0.0)
            else:
                row("added", None, j1 + j, 0.0)
    return _across_the_order(rows, a, b, old, new)


def _across_the_order(
    rows: list[dict], a: list[str], b: list[str], old: list[dict], new: list[dict]
) -> list[dict]:
    """Pair what the in-order pass left over. Best pairs first; each unit is used once. The row
    stays where the unit stood in the older version."""
    gone = [r["_old"] for r in rows if r["change"] == "removed" and a[r["_old"]]]
    came = [r["_new"] for r in rows if r["change"] == "added" and b[r["_new"]]]
    likeness = sorted(
        (
            (-sim, i, j)
            for i in gone
            for j in came
            if (sim := 1.0 if a[i] == b[j] else similarity(old[i]["text"], new[j]["text"])) >= MATCH
        ),
    )
    pair: dict[int, tuple[int, float]] = {}
    taken: set[int] = set()
    for neg, i, j in likeness:
        if i not in pair and j not in taken:
            pair[i] = (j, -neg)
            taken.add(j)
    out = []
    for r in rows:
        i, j = r.pop("_old"), r.pop("_new")
        if r["change"] == "added" and j in taken:
            continue
        if r["change"] == "removed" and i in pair:
            j, sim = pair[i]
            same_words = a[i] == b[j]
            renumbered = same_words and old[i]["label"] != new[j]["label"]
            removed, added = (
                ("", "") if same_words else word_changes(old[i]["text"], new[j]["text"])
            )
            r.update(
                change="renumbered" if renumbered else "moved",
                similarity=round(sim, 3),
                to_seg=new[j].get("seg", 0),
                to_label=new[j]["label"],
                to_brackets=new[j]["n_brackets"],
                words_removed=removed,
                words_added=added,
                to_text=new[j]["text"],
            )
        out.append(r)
    return out


def chains(docs: pd.DataFrame) -> dict[str, list[dict]]:
    """Versions of each text, in order. Only records that carry a chain key."""
    d = docs[docs["codocMainItemId"].notna() & (docs["codocMainItemId"].astype(str) != "")].copy()
    d["_v"] = d["version"].fillna(0.0)
    d["_p"] = d["publicationDate"].fillna("")
    d = d.sort_values(["codocMainItemId", "_v", "_p", "id"])
    return {
        str(k): g.drop(columns=["_v", "_p"]).to_dict("records")
        for k, g in d.groupby("codocMainItemId")
    }


def run(study: Path) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    docs = pd.read_parquet(out_root / "documents.parquet")
    segs = pd.read_parquet(out_root / "segments.parquet")
    units = {
        int(i): g[g["kind"] != "bracket"]
        .sort_values("seg")[["seg", "kind", "label", "text", "n_brackets"]]
        .to_dict("records")
        for i, g in segs.groupby("id")
    }
    rows, summary, fates = [], [], []
    for key, versions in chains(docs).items():
        held = [v for v in versions if int(v["id"]) in units]
        summary.append(
            {
                "chain": key,
                "symbol_first": versions[0].get("symbol") or "",
                "title": versions[0].get("title") or "",
                "session": versions[0].get("session") or "",
                "versions_in_index": len(versions),
                "versions_with_text": len(held),
                "versions_withdrawn": sum(1 for v in versions if v.get("unpublished")),
            }
        )
        since: dict[tuple[str, str], dict] = {}
        for prev, nxt in zip(held, held[1:], strict=False):
            pair = {
                "chain": key,
                "from_id": int(prev["id"]),
                "to_id": int(nxt["id"]),
                "from_version": prev.get("version"),
                "to_version": nxt.get("version"),
                "from_symbol": prev.get("symbol") or "",
                "to_symbol": nxt.get("symbol") or "",
            }
            old_units, new_units = units[int(prev["id"])], units[int(nxt["id"])]
            changed = align(old_units, new_units)
            rows += [{**pair, **r} for r in changed]
            # held since: carried forward only while the same words stand in every version between
            open_now = brackets.held(old_units)
            since = {k: since.get(k, prev) for k in open_now}
            for f in brackets.fates(old_units, new_units, changed):
                first = since[(f["kind"], norm(f["text"]))]
                fates.append(
                    {
                        **pair,
                        **f,
                        "held_since_id": int(first["id"]),
                        "held_since_version": first.get("version"),
                        "held_since_symbol": first.get("symbol") or "",
                    }
                )
    cols = [
        "chain",
        "from_id",
        "to_id",
        "from_version",
        "to_version",
        "from_symbol",
        "to_symbol",
        "change",
        "similarity",
        "from_seg",
        "to_seg",
        "from_label",
        "to_label",
        "from_brackets",
        "to_brackets",
        "words_removed",
        "words_added",
        "from_text",
        "to_text",
    ]
    ch = pd.DataFrame(rows, columns=cols)
    ch.to_parquet(out_root / "changes.parquet", index=False)
    bf = pd.DataFrame(
        fates,
        columns=[
            *cols[:7],
            *brackets.COLUMNS,
            "held_since_id",
            "held_since_version",
            "held_since_symbol",
        ],
    )
    bf["word_lists"] = brackets.LISTS_STATUS
    bf.to_parquet(out_root / "bracket-fates.parquet", index=False)
    sm = pd.DataFrame(summary)
    sm.to_csv(out_root / "version-chains.csv", index=False)
    # reader's copies, from the same frames in the same step
    copies = {
        name: readercopy.write(frame, out_root / f"{name}.xlsx")
        for name, frame in (("changes", ch), ("bracket-fates", bf), ("version-chains", sm))
    }
    return {
        "texts": len(sm),
        "texts_with_two_or_more_versions_held": int((sm["versions_with_text"] >= 2).sum()),
        "version_pairs_compared": int(ch[["from_id", "to_id"]].drop_duplicates().shape[0]),
        "rows": len(ch),
        "by_change": {k: int(v) for k, v in ch["change"].value_counts().items()},
        "brackets_and_options_followed": len(bf),
        "by_fate": {k: int(v) for k, v in bf["fate"].value_counts().items()},
        "reader_copies": sorted(f"{n}.xlsx" for n in copies),
        "reader_copy_cells_cut": sum(c["cells_cut"] for c in copies.values()),
    }


EYE_PAIRS = 5
EYE_SEED = 12
EYE_COLUMNS = ("right (yes / no / unsure)", "note")


def eye_check(changes: pd.DataFrame, pairs: int = EYE_PAIRS, seed: int = EYE_SEED) -> pd.DataFrame:
    """A sheet for a person to mark: every 'moved' and 'renumbered' unit of a few version pairs.

    The pairs are drawn at random, with a fixed seed, from the pairs that have at least one such
    unit, so the choice does not depend on what the units say. The two answer columns are left
    empty: nothing here fills them in.
    """
    paired = changes[changes["change"].isin(["moved", "renumbered"])]
    keys = paired[["from_id", "to_id"]].drop_duplicates().sort_values(["from_id", "to_id"])
    drawn = keys.sample(n=min(pairs, len(keys)), random_state=seed)
    out = paired.merge(drawn, on=["from_id", "to_id"]).sort_values(["from_id", "to_id", "from_seg"])
    out = out[
        [
            "from_symbol",
            "to_symbol",
            "from_id",
            "to_id",
            "from_version",
            "to_version",
            "change",
            "similarity",
            "from_label",
            "to_label",
            "from_text",
            "to_text",
        ]
    ].reset_index(drop=True)
    for c in EYE_COLUMNS:
        out[c] = ""
    return out


def eye_check_all(
    changes: pd.DataFrame, pairs: int = EYE_PAIRS, seed: int = EYE_SEED
) -> pd.DataFrame:
    """Every unit of the same version pairs as ``eye_check``, whatever its label, in the order of
    the older version: the sheet the 90 per cent test is made on (proposal, Annex C.2). The last
    column is for a pairing the code missed, which counts as a disagreement."""
    drawn = eye_check(changes, pairs, seed)[["from_id", "to_id"]].drop_duplicates()
    out = changes.merge(drawn.astype(changes[["from_id", "to_id"]].dtypes), on=["from_id", "to_id"])
    out = out[list(eye_check(changes.iloc[0:0]).columns[:-2])].reset_index(drop=True)
    for c in (*EYE_COLUMNS, "missed pairing (label of the unit it belongs with)"):
        out[c] = ""
    return out


EYE_MISSED = "missed pairing (label of the unit it belongs with)"
EYE_ANSWERS = ("yes", "no", "unsure")
EYE_PASS = 0.90  # proposal, Annex C.2: set before any unit was marked


def _eye_marks(sheet: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """The answer of each row in lower case ('' when empty) and whether a missed pairing is noted."""

    def text(col: str) -> pd.Series:
        if col not in sheet.columns:
            return pd.Series("", index=sheet.index)
        return sheet[col].fillna("").astype(str).str.strip()

    right = text(EYE_COLUMNS[0]).str.lower()
    odd = sorted(set(right) - {*EYE_ANSWERS, ""})
    if odd:
        raise ValueError(
            f"answers that are not yes, no or unsure: {', '.join(odd)}. Nothing was counted."
        )
    return right, text(EYE_MISSED) != ""


def eye_check_score(sheet: pd.DataFrame) -> dict:
    """Count a person's marks on an eye-check sheet. Nothing here marks a unit or guesses a mark.

    A false move is a 'moved' or 'renumbered' unit marked 'no'. On the sheet with every unit, a
    unit agrees when it is marked 'yes' and no missed pairing is noted beside it; 'no', 'unsure'
    and a missed pairing all count as disagreement, so the share is the lowest the marks allow.
    The counts of false moves and the share are given only when every unit they rest on is marked:
    a part-marked sheet gives how far the marking has got and no result.
    """
    right, missed = _eye_marks(sheet)
    paired = sheet["change"].isin(["moved", "renumbered"])
    marked = (right != "") | missed
    out = {
        "units": len(sheet),
        "marked": int(marked.sum()),
        "unmarked": int((~marked).sum()),
        "yes": int((right == "yes").sum()),
        "no": int((right == "no").sum()),
        "unsure": int((right == "unsure").sum()),
        "moved_and_renumbered": int(paired.sum()),
        "moved_and_renumbered_marked": int((paired & (right != "")).sum()),
        "false_moves": None,
        "moves_unsure": None,
    }
    if paired.any() and (right[paired] != "").all():
        out["false_moves"] = int((paired & (right == "no")).sum())
        out["moves_unsure"] = int((paired & (right == "unsure")).sum())
    if EYE_MISSED in sheet.columns:
        out["missed_pairings"] = int(missed.sum())
        out["agreement"] = out["passes"] = None
        out["pass_mark"] = EYE_PASS
        if len(sheet) and not out["unmarked"]:
            agree = int(((right == "yes") & ~missed).sum())
            out["agree"] = agree
            out["agreement"] = round(agree / len(sheet), 4)
            out["passes"] = agree >= EYE_PASS * len(sheet)
    out["status"] = (
        "not marked"
        if not out["marked"]
        else "complete"
        if not out["unmarked"]
        else f"part marked: {out['marked']} of {out['units']}"
    )
    return out


def _eye_path(study: Path, everything: bool) -> Path:
    name = "eye-check-all.xlsx" if everything else "eye-check.xlsx"
    return study / "data" / "processed" / "proceedings" / name


def eye_check_score_run(study: Path, everything: bool = False) -> dict:
    """Read the marked sheet, count the marks and write the counts beside it."""
    path = _eye_path(study, everything)
    sheet = pd.read_excel(path, dtype=str, keep_default_na=False)
    out = {"file": str(path), **eye_check_score(sheet)}
    result = path.with_name(path.stem + "-score.json")
    result.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return {**out, "written": str(result)}


def eye_check_run(study: Path, everything: bool = False) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    path = _eye_path(study, everything)
    if path.is_file():
        right, missed = _eye_marks(pd.read_excel(path, dtype=str, keep_default_na=False))
        if n := int(((right != "") | missed).sum()):
            raise SystemExit(
                f"{path.name} holds {n} marked unit(s); drawing the sheet again would erase them. "
                "Nothing written. Move the marked sheet away first if a new one is wanted."
            )
    changes = pd.read_parquet(out_root / "changes.parquet")
    if everything:
        sheet = eye_check_all(changes)
        copy = readercopy.write(sheet, out_root / "eye-check-all.xlsx")
        return {
            "file": str(out_root / "eye-check-all.xlsx"),
            "version_pairs": int(sheet[["from_id", "to_id"]].drop_duplicates().shape[0]),
            "units": len(sheet),
            "by_change": {k: int(v) for k, v in sheet["change"].value_counts().items()},
            "cells_cut": copy["cells_cut"],
        }
    sheet = eye_check(changes)
    copy = readercopy.write(sheet, out_root / "eye-check.xlsx")
    return {
        "file": str(out_root / "eye-check.xlsx"),
        "version_pairs": int(sheet[["from_id", "to_id"]].drop_duplicates().shape[0]),
        "units": len(sheet),
        "by_change": {k: int(v) for k, v in sheet["change"].value_counts().items()},
        "cells_cut": copy["cells_cut"],
    }
