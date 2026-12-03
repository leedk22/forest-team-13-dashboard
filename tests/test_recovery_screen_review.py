"""Pull request #36 review: the computed sentences and tile changes on the
Market recovery screen, against the same independent SQL as the AC tests.
"""

from streamlit.testing.v1 import AppTest

from test_recovery_screen import _independent_boroughs, _independent_years, screen  # noqa: F401


def test_opening_takeaway_names_each_boroughs_verdict(screen):
    assert screen.markdown[0].value == (
        "### Manhattan and Queens are recovered; "
        "Brooklyn, Bronx and Staten Island are partly recovered"
    )


def test_section_headlines_count_the_boroughs(engine, screen):
    rows = _independent_boroughs(engine).values()
    recovered = sum(r["Verdict"] == "recovered" for r in rows)
    deals = sum(r["Deals 2026"] >= r["Deals 2023"] for r in rows)
    price = sum(r["$/sq ft 2026"] >= r["$/sq ft 2023"] for r in rows)
    headlines = [h.value for h in screen.subheader]
    assert f"{recovered} of 5 boroughs have fully recovered" in headlines
    assert (
        f"{deals} of 5 boroughs have at least as many deals as in 2023; "
        f"{price} of 5 are at or above their 2023 price"
    ) in headlines


def test_tile_changes_since_2023(engine, screen):
    years = _independent_years(engine)
    changes = {m.label: m.delta for m in screen.metric}
    assert changes["2026 deals"] == f"+{years[2026][0] - years[2023][0]:,} vs 2023"
    change = years[2026][1] - years[2023][1]
    places = 2 if change < 10 else 0  # cents under $10 (design.md, "Numbers")
    assert changes["2026 median price per sq ft"] == f"+${change:,.{places}f} vs 2023"


def test_a_gain_is_gray_and_a_loss_is_red():
    def page():
        from dashboard import charts

        charts.kpi_row([
            {"label": "Up", "value": 2, "kind": "count", "delta": 1},
            {"label": "Down", "value": 1, "kind": "count", "delta": -1},
        ])

    up, down = AppTest.from_function(page).run().metric
    assert up.proto.color != down.proto.color
    assert up.proto.MetricColor.Name(up.proto.color) == "GRAY"
    assert down.proto.MetricColor.Name(down.proto.color) == "RED"
