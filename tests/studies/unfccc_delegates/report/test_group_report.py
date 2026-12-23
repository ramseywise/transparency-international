"""group_report redraws report sections 5.3-5.7 for one group. These tests hold that the group's numbers are
the report's numbers restricted to the group (nothing redefined), and that a bad group stops the run."""

import pandas as pd
import pytest

from ti.studies.unfccc_delegates.report import group_report as G
from ti.studies.unfccc_delegates.report import report_final as R

needs_data = pytest.mark.skipif(not R.SOURCE.exists(), reason="delegates.csv not present")


def test_slug():
    assert G.slug("EU and its member states") == "eu-and-its-member-states"
    assert G.slug("EU") == "eu"


@needs_data
def test_unknown_group_or_misspelt_delegation_stops():
    d = R.load()
    with pytest.raises(SystemExit):
        G.members(d, group="Not a group")
    with pytest.raises(SystemExit):
        G.members(d, delegations=["Germany", "Germny"])


@needs_data
def test_group_counts_equal_the_report_restricted_to_the_group(tmp_path):
    d = R.load()
    out = G.run(group="EU", out_root=tmp_path)
    full = R.build_tables(d)["by_delegation"].set_index("delegation")
    mine = pd.read_csv(out / "tables/by_delegation.csv").set_index("delegation")
    eu = sorted(d.delegation[d["bloc: EU"]].unique())
    assert sorted(mine.index) == eu
    cols = [
        "delegates",
        "business",
        "business_party",
        "business_overflow",
        "tier_1",
        "tier_2",
        "from_sector_code",
        "draft_tier_3",
        "renewables_only",
        "fossil_open",
    ]
    pd.testing.assert_frame_equal(
        mine.loc[eu, cols], full.loc[eu, cols], check_dtype=False, check_names=False
    )
    for c in G.CHARTS:
        assert (out / "charts" / c).stat().st_size > 10_000
    assert "Section 5.6" in (out / "numbers.md").read_text()


@needs_data
@pytest.mark.parametrize("group", ["Mountain Group", "BASIC"])
def test_count_axes_tick_only_whole_numbers(group):
    """A small group (Mountain Group, 25 business delegates) once got ticks at 2.5 and 7.5 labelled "2" and "8";
    the first fix then crowded BASIC's sector axis with ten ticks that ran together."""
    d = R.load()
    _, dels = G.members(d, group=group)
    s = G.subset(d, dels)
    T, full_T = R.build_tables(s), {"kind_by_group": R.build_tables(d)["kind_by_group"]}
    bad = []

    def put(fig, fname):
        fig.canvas.draw()
        for ax in fig.axes:
            lo, hi = sorted(ax.get_xlim())
            ticks = [t for t in ax.get_xticks() if lo - 1e-9 <= t <= hi + 1e-9]
            bad.extend((fname, t) for t in ticks if abs(t - round(t)) > 1e-9)
            if len(ticks) > 8:
                bad.append((fname, f"{len(ticks)} ticks"))
        G.plt.close(fig)

    G.chart4(T, full_T, group, put)
    G.chart5(T, group, put)
    G.chart6(T, group, put)
    G.chart7(T, group, put)
    assert not bad, bad


def _toy():
    """Five delegations of 10 delegates: two mostly public office, one civil society, one business, one unknown."""
    cols = R.K6
    rows = {
        "A": [6, 2, 0, 1, 1, 0],
        "B": [8, 1, 0, 1, 0, 0],
        "C": [2, 5, 1, 2, 0, 0],
        "D": [1, 1, 0, 7, 1, 0],
        "E": [1, 1, 0, 2, 3, 3],
    }
    t = (
        pd.DataFrame.from_dict(rows, orient="index", columns=cols)
        .rename_axis("delegation")
        .reset_index()
    )
    t["delegates"] = t[cols].sum(axis=1)
    t["business"] = t["business"]
    t["business_party"] = [1, 1, 2, 2, 2]
    t["business_overflow"] = [0, 0, 0, 5, 0]
    return t


def test_chart4_order_public_then_civil_then_business_then_unknown():
    assert list(G.chart4_order(_toy()).index) == ["B", "A", "C", "D", "E"]


def test_chart5_order_runs_by_total_business():
    t = _toy()
    assert list(G.chart5_order(t, by="business_party", k=3).index) == ["D", "C", "E"]
    s = G.chart5_order(t)
    assert list(s.business) == sorted(s.business, reverse=True)


@needs_data
@pytest.mark.parametrize("group", ["African Group", "Umbrella Group"])
def test_chart_orders_on_real_groups(group):
    d = R.load()
    t = R.build_tables(G.subset(d, G.members(d, group=group)[1]))["by_delegation"]
    o = G.chart4_order(t)
    blocks = o[R.K6].div(o[R.K6].sum(axis=1), axis=0)
    unknown = blocks[R.U_NAMED] + blocks[R.U_NOORG]
    assert unknown.iloc[-1] >= unknown.iloc[0]
    for col in ("business_party", "business_overflow"):
        s = G.chart5_order(t, by=col)
        assert list(s.business) == sorted(s.business, reverse=True)
