"""One human review round: what is recorded for each confidence level, and the adjudication record.

The round itself needs the lead researcher: the sample is drawn as the codebook specifies
(`sampling.py`), the sheets are filled in by a person (`review_sheet.py`), and nothing here fills
one in. This module turns completed sheets into the figures issue 6 asks for and keeps them apart:

  by_level         for each confidence level: labels checked, overturned, those that should have
                   been "unknown", and accuracy with its confidence interval (`stats.py`)
  error_patterns   the overturned labels by any column, such as kind of body or category, as counts
  disagreement     two reviewers on the same cases: raw agreement and kappa (`stats.agreement`)
  summary          the five things a report keeps apart and never folds into one accuracy figure:
                   classification error, unknown organisations, sampling uncertainty, source
                   coverage, reviewer disagreement
  adjudicate       one line per override, added to a file that is only ever added to. It holds the
                   original classification, the reviewer's decision, the reason, the evidence and the
                   codebook version. The original label is never overwritten: no function here
                   writes to a classification or to a look-up record.

Nothing here changes a definition, a label or a threshold. No round has been run: every function
is tested on invented sheets only.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pandas as pd

from ti.studies.unfccc_delegates.validation import stats

UNKNOWN = "unknown"

# What an adjudication record is about. The same record serves all four.
KINDS = (
    "review override",
    "source contradicts the label",
    "not covered by the codebook",
    "new evidence",
)
REQUIRED = (
    "org_id",
    "field",
    "original_label",
    "reviewer_decision",
    "reason",
    "evidence",
    "codebook_version",
    "reviewer",
    "date",
    "kind",
)
# A reviewer is a code, never a name (rule 8): "R1", "R2".
REVIEWER = re.compile(r"R[1-9]\d{0,2}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class NotRecorded(ValueError):
    """The adjudication line is incomplete and was not written."""


def _checked(sample: pd.DataFrame, truth_col: str) -> pd.DataFrame:
    """The rows a reviewer filled in. An empty answer is not a judgement and is never counted."""
    answered = sample[truth_col].fillna("").astype(str).str.strip() != ""
    return sample[answered].copy()


def by_level(
    sample: pd.DataFrame,
    level_col: str,
    pred_col: str,
    truth_col: str,
    stratum_col: str = "stratum",
    population: Mapping[Any, int] | pd.Series | None = None,
    conf: float = 0.95,
) -> pd.DataFrame:
    """For each confidence level, and for all levels together (``ALL``):

    ``n_checked``; ``overturned`` (the reviewer's label differs); ``should_be_unknown`` (the reviewer
    says "unknown" where the classification gave a label); ``accuracy`` with ``ci_low``, ``ci_high``
    and ``margin``, the weighted estimate of ``stats.accuracy_by_group``. Rows with no reviewer
    answer are left out and counted in ``not_answered``.
    """
    done = _checked(sample, truth_col)
    if done.empty:
        raise ValueError("no row has a reviewer's answer; there is nothing to measure")
    pred = done[pred_col].astype(str).str.strip()
    truth = done[truth_col].astype(str).str.strip()
    done["_correct"] = pred == truth
    done["_to_unknown"] = (truth == UNKNOWN) & (pred != UNKNOWN)
    acc = stats.accuracy_by_group(done, level_col, "_correct", stratum_col, population, conf)

    def counts(rows: pd.DataFrame, all_rows: pd.DataFrame) -> dict:
        return {
            "overturned": int((~rows["_correct"]).sum()),
            "should_be_unknown": int(rows["_to_unknown"].sum()),
            "not_answered": int(len(all_rows) - len(rows)),
        }

    extra = []
    for level in acc[level_col]:
        if level == "ALL":
            extra.append(counts(done, sample))
        else:
            extra.append(counts(done[done[level_col] == level], sample[sample[level_col] == level]))
    out = pd.concat([acc, pd.DataFrame(extra)], axis=1)
    return out[
        [
            level_col,
            "n_checked",
            "overturned",
            "should_be_unknown",
            "not_answered",
            "N_population",
            "accuracy",
            "ci_low",
            "ci_high",
            "margin",
            "notes",
        ]
    ]


def error_patterns(sample: pd.DataFrame, by: str, pred_col: str, truth_col: str) -> pd.DataFrame:
    """Overturned labels by one column (kind of body, category): ``n_checked`` and ``overturned``
    as counts. No rate: these are sample counts, unweighted, and small groups are not to be
    over-read."""
    done = _checked(sample, truth_col)
    wrong = done[pred_col].astype(str).str.strip() != done[truth_col].astype(str).str.strip()
    g = done.assign(_wrong=wrong).groupby(done[by].fillna("").astype(str))
    out = pd.DataFrame({"n_checked": g.size(), "overturned": g["_wrong"].sum().astype(int)})
    return out.reset_index().rename(columns={"index": by}).sort_values(by).reset_index(drop=True)


def disagreement(
    sheets: pd.DataFrame, reviewer_col: str, case_col: str, truth_col: str
) -> dict[str, Any]:
    """Two reviewers on the same cases. With one reviewer it says so and gives no figure."""
    done = _checked(sheets, truth_col)
    reviewers = sorted(done[reviewer_col].astype(str).unique())
    if len(reviewers) < 2:
        return {
            "skipped": f"{len(reviewers)} reviewer(s); disagreement needs two on the same cases"
        }
    if len(reviewers) > 2:
        return {"skipped": f"{len(reviewers)} reviewers; only pairs are compared, name two"}
    wide = done.pivot(index=case_col, columns=reviewer_col, values=truth_col).dropna()
    if wide.empty:
        return {"skipped": "the two reviewers share no case"}
    a, b = (wide[r].astype(str).str.strip() for r in wide.columns)
    return {
        "reviewers": reviewers,
        "disagreed": int((a != b).sum()),
        **stats.agreement(a, b),
    }


def summary(
    sample: pd.DataFrame,
    level_col: str,
    pred_col: str,
    truth_col: str,
    stratum_col: str = "stratum",
    population: Mapping[Any, int] | pd.Series | None = None,
    source_col: str | None = None,
    second_reviews: pd.DataFrame | None = None,
    reviewer_col: str = "reviewer",
    case_col: str = "case",
) -> dict[str, Any]:
    """The five figures, each under its own name. They are not added up anywhere."""
    levels = by_level(sample, level_col, pred_col, truth_col, stratum_col, population)
    done = _checked(sample, truth_col)
    all_row = levels[levels[level_col] == "ALL"].iloc[0]
    coverage: dict[str, Any] = {"skipped": "no source column named"}
    if source_col:
        has = done[source_col].fillna("").astype(str).str.strip() != ""
        coverage = {"n_checked": int(len(done)), "with_a_source": int(has.sum())}
    return {
        "classification_error": {
            "n_checked": int(all_row["n_checked"]),
            "overturned": int(all_row["overturned"]),
            "by_level": levels.to_dict("records"),
        },
        "unknown_organisations": {
            "classified_unknown": int((done[pred_col].astype(str).str.strip() == UNKNOWN).sum()),
            "should_be_unknown": int(all_row["should_be_unknown"]),
        },
        "sampling_uncertainty": {
            "accuracy": float(all_row["accuracy"]),
            "ci_low": float(all_row["ci_low"]),
            "ci_high": float(all_row["ci_high"]),
            "not_answered": int(all_row["not_answered"]),
        },
        "source_coverage": coverage,
        "reviewer_disagreement": (
            disagreement(second_reviews, reviewer_col, case_col, truth_col)
            if second_reviews is not None
            else {"skipped": "one reviewer"}
        ),
    }


def adjudicate(path: Path, record: Mapping[str, Any]) -> dict:
    """Add one adjudication line to ``path``. The file is only ever added to; an earlier line is
    never changed, and neither is the classification the line is about."""
    line = {k: str(record.get(k, "")).strip() for k in REQUIRED}
    missing = [k for k, v in line.items() if not v]
    if missing:
        raise NotRecorded(f"not written: no {', '.join(missing)}")
    if line["kind"] not in KINDS:
        raise NotRecorded(f"not written: kind must be one of {', '.join(KINDS)}")
    if not REVIEWER.fullmatch(line["reviewer"]):
        raise NotRecorded("not written: the reviewer is a code such as R1, not a name")
    if not DATE.fullmatch(line["date"]):
        raise NotRecorded("not written: the date is written as 2026-12-26")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
    return line


def adjudications(path: Path) -> pd.DataFrame:
    """Every line, in the order written. Two lines on the same label are both kept: the later one
    does not replace the earlier."""
    if not path.exists():
        return pd.DataFrame(columns=list(REQUIRED))
    rows = [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]
    return pd.DataFrame(rows, columns=list(REQUIRED))
