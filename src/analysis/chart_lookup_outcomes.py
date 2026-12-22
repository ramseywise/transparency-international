"""Outcome of the one-pass look-ups in the sector and energy queue, by delegation.

Organisations, not delegates. Reads the saved records, changes none. Provisional.
Run from the study folder:
    PYTHONPATH=src:../src uv run python -I -m analysis.chart_lookup_outcomes
Output: outputs/review-lists/6_lookup_outcome_by_delegation.csv and .png
"""
import csv
import json
import os
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

QUEUE = "data/processed/one-pass/sector_queue_inputs.json"
RECORDS = "data/processed/one-pass/records/"
OUT = "outputs/review-lists/6_lookup_outcome_by_delegation"
COLS = ["identified, quote found on the page", "identified, quote not confirmed", "not identified"]
COLOURS = ["#257de0", "#f47230", "#00b894"]
MIN_ORGS = 12  # delegations with fewer looked-up organisations go into "all others"


def outcome(d: dict) -> str:
    if d.get("identified") != "yes":
        return COLS[2]
    return COLS[0] if d.get("check") == "quote on page" else COLS[1]


def main() -> None:
    by = defaultdict(lambda: dict.fromkeys(COLS, 0))
    waiting = 0
    for e in json.load(open(QUEUE)):
        f = RECORDS + e["key"] + ".json"
        if not os.path.exists(f):
            waiting += 1
            continue
        d = json.load(open(f))
        by[d.get("delegation") or e["delegation"]][outcome(d)] += 1
    rows = [{"delegation": k, **v, "looked_up": sum(v.values())} for k, v in by.items()]
    for r in rows:
        r["share_not_identified"] = round(r[COLS[2]] / r["looked_up"], 3)
    rows.sort(key=lambda r: (-r["share_not_identified"], -r["looked_up"]))
    total = {c: sum(r[c] for r in rows) for c in COLS}
    n = sum(total.values())
    with open(OUT + ".csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        w.writerow({"delegation": "ALL", **total, "looked_up": n,
                    "share_not_identified": round(total[COLS[2]] / n, 3)})
    print(f"{n} looked up, {waiting} in the queue not yet looked up")
    print({c: (v, round(100 * v / n)) for c, v in total.items()})

    big = [r for r in rows if r["looked_up"] >= MIN_ORGS]
    rest = [r for r in rows if r["looked_up"] < MIN_ORGS]
    other = {c: sum(r[c] for r in rest) for c in COLS}
    bars = [("All delegations", total)] + [(r["delegation"], r) for r in big] + [
        (f"All others ({len(rest)} delegations)", other)]
    bars.reverse()
    fig, ax = plt.subplots(figsize=(9, 0.34 * len(bars) + 1.8))
    for i, (name, r) in enumerate(bars):
        tot = sum(r[c] for c in COLS)
        left = 0.0
        for c, col in zip(COLS, COLOURS):
            w_ = 100 * r[c] / tot
            ax.barh(i, w_, left=left, color=col, height=0.62, edgecolor="white", linewidth=1.5,
                    label=c if i == 0 else None)
            if c == COLS[2] and w_ > 8:
                ax.text(left + w_ - 1, i, f"{w_:.0f}%", ha="right", va="center",
                        color="white", fontsize=8)
            left += w_
        ax.text(101, i, f"{tot}", va="center", fontsize=8, color="#666666")
    ax.set_yticks(range(len(bars)))
    ax.set_yticklabels([b[0] for b in bars], fontsize=9, color="#191919")
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.set_xlim(0, 108)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=8, color="#666666")
    ax.text(101, len(bars) - 0.35, "orgs", fontsize=8, color="#666666")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")
    ax.tick_params(length=0)
    ax.set_title("Which businesses the web look-up could not identify, by delegation\n"
                 f"Share of organisations looked up (delegations with {MIN_ORGS} or more). "
                 "Provisional, unchecked.", fontsize=10, loc="left", color="#191919")
    h, l = ax.get_legend_handles_labels()
    ax.legend(h, l, loc="upper center", bbox_to_anchor=(0.45, -0.06), ncol=3, frameon=False,
              fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT + ".png", dpi=160)


if __name__ == "__main__":
    main()
