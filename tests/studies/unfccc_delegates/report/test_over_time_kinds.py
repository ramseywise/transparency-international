"""Shared chart code in ti.studies.unfccc_delegates.report.over_time: the kind-coloured alluvial added for panel A of the EU chart EU-1
must leave the original fossil-only colouring unchanged."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from ti.studies.unfccc_delegates.report import over_time as O


def test_ribbon_style_default_keeps_old_colours():
    fossil = O.LABELS[0]
    assert O.ribbon_style(fossil, O.LABELS + [O.GREY_L], O.COLOUR, False) == (O.COLOUR[fossil], 0.6)
    assert O.ribbon_style(O.GREY_L, O.LABELS + [O.GREY_L], O.COLOUR, False) == ("#a6a6a6", 0.35)


def test_ribbon_style_with_full_palette_colours_every_category():
    col = {**O.COLOUR, "public office": "#2a78d6"}
    cats = O.LABELS + ["public office"]
    assert O.ribbon_style("public office", cats, col, True) == ("#2a78d6", 0.4)
    assert O.ribbon_style(O.LABELS[0], cats, col, True) == (O.COLOUR[O.LABELS[0]], 0.6)
    assert O.ribbon_style("not in cats", cats, col, True)[0] == "#a6a6a6"


def test_alluvial_draws_custom_categories():
    b = O.BADGES[0]
    cats = [O.LABELS[0], "public office"]
    col = {O.LABELS[0]: "#a51c45", "public office": "#2a78d6"}
    nodes = {(c, b, l): 5 for c in O.YEARS for l in cats}
    fl = pd.DataFrame(
        [
            {
                "cop_from": c0,
                "cop_to": c1,
                "badge_from": b,
                "label_from": "public office",
                "badge_to": b,
                "label_to": "public office",
                "persons": 3,
            }
            for c0, c1 in zip(O.YEARS, O.YEARS[1:], strict=False)
        ]
    )
    fig, ax = plt.subplots()
    O.alluvial(ax, nodes, fl, False, gap=1, badges=[b], cats=cats, colours=col)
    faces = {matplotlib.colors.to_hex(p.get_facecolor()) for p in ax.patches}
    plt.close(fig)
    assert "#2a78d6" in faces and "#a51c45" in faces
