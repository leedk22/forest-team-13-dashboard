"""Issue #25: borough, property type and neighborhood filters on the Best value
screen (AC-18, AC-19, AC-20).

Issue #21's tests prove the figures for Brooklyn walk-ups and Crown Heights.
These pick other choices in the sidebar, as a viewer would, and check that the
bars, tiles, yearly line and yearly table follow them. Every figure is
compared with the independent calculation from Issue #17 (deals rebuilt row by
row from the raw `sale` table, medians worked out in pandas), not with
dashboard/metrics.py.
"""

import json

import pytest
from streamlit.testing.v1 import AppTest

from test_best_value import _independent_deals, _neighborhood_id
from test_momentum_screen import _values, _words
from test_value_screen import APP, SCREEN, _bars, _tile, _year_line, read_names

BOROUGH_IDS = {"Manhattan": 1, "Bronx": 2, "Brooklyn": 3, "Queens": 4, "Staten Island": 5}
TYPES = {"Walk-ups": (7, 14), "Offices": (18,), "Warehouses": (25,), "Vacant land": (5, 26)}
# (borough, property type) choices that differ from the opening Brooklyn walk-ups.
CHOICES = [
    ("Queens", "Walk-ups"),
    ("Manhattan", "Offices"),
    ("Queens", "Warehouses"),
    ("Staten Island", "Vacant land"),
    ("Bronx", "Walk-ups"),
]
MIN_DEALS = 10


@pytest.fixture(scope="module")
def deals(engine):
    return _independent_deals(engine)


@pytest.fixture(scope="module")
def names(engine):
    return read_names(engine)


def _pick(app, label: str, choice: str):
    boxes = [b for b in app.sidebar.selectbox if b.label == label]
    assert boxes, f"No '{label}' dropdown in the sidebar"
    options = [o for o in boxes[0].options if str(o).upper() == choice.upper()]
    assert options, f"'{choice}' is not an option under '{label}': {boxes[0].options}"
    app = boxes[0].set_value(options[0]).run()
    assert not app.exception, [e.message for e in app.exception]
    return app


def _open(borough: str, type_name: str, hood: str | None = None):
    """The Best value screen with these sidebar choices made."""
    app = AppTest.from_file(str(APP), default_timeout=90).run()
    radio = app.sidebar.radio[0]
    app = radio.set_value(next(o for o in radio.options if SCREEN in o)).run()
    app = _pick(app, "Borough", borough)
    app = _pick(app, "Property type", type_name)
    if hood:
        app = _pick(app, "Neighborhood", hood)
    return app


def _metric(app, label: str):
    """The tile with exactly this label, ignoring case."""
    tiles = [m for m in app.metric if m.label.upper() == label.upper()]
    assert tiles, f"No tile labeled '{label}': {[m.label for m in app.metric]}"
    return tiles[0]


def _bar_order(app) -> list[str]:
    """How each bar chart sorts its neighborhoods from the bottom up."""
    specs = [json.loads(e.proto.spec) for e in app.get("plotly_chart")]
    return [s["layout"]["yaxis"].get("categoryorder") for s in specs
            if any(t.get("type") == "bar" for t in s["data"])]


def _ranking(deals, names, borough: str, type_name: str):
    """Jan-Sep 2026, one borough and type: neighborhoods with at least 10 priced
    deals, keyed by upper-case name, most space per $1 million first."""
    d = deals[(deals["year"] == 2026) & (deals["borough_id"] == BOROUGH_IDS[borough])
              & deals["deal_category"].isin(TYPES[type_name])]
    priced = d.dropna(subset=["price_per_sq_ft"]).groupby("neighborhood_id")["price_per_sq_ft"]
    out = priced.agg(["size", "median"])
    out = out[out["size"] >= MIN_DEALS]
    out["space"] = 1_000_000 / out["median"]
    return out.sort_values("space", ascending=False).rename(index=names)


def _neighborhood_options(app) -> list[str]:
    return [str(o).upper() for b in app.sidebar.selectbox if b.label == "Neighborhood"
            for o in b.options]


@pytest.mark.parametrize("borough, type_name", CHOICES)
def test_ac18_value_filter_reconciles(deals, names, borough, type_name):
    """AC-18: the ranked bars, the best-buy tile and the Neighborhood list
    follow the chosen borough and property type."""
    expected = _ranking(deals, names, borough, type_name)
    assert len(expected) >= 1, "This choice should have a qualifying neighborhood"
    app = _open(borough, type_name)

    bars = _bars(app)
    assert sorted(bars) == sorted(expected.index)
    for name, value in bars.items():
        assert abs(value - expected.loc[name, "space"]) < 0.5, name
    assert sorted(_neighborhood_options(app)) == sorted(expected.index)
    assert abs(_tile(app, "per $1") - expected["space"].iloc[0]) <= 0.5
    # One qualifying neighborhood: "is the only neighborhood" (#44); else "buys the most space".
    verb = "is the only neighborhood" if len(expected) == 1 else "buys the most space"
    headline = f"In {borough}, {expected.index[0]} {verb}"
    assert headline.upper() in _words(app).upper(), "The takeaway names the winner"
    # "total ascending" draws the largest bar at the top.
    assert _bar_order(app) == ["total ascending"], "Bars run from most to least space"


def test_ac18_value_filter_nothing_to_show(deals, names):
    """AC-18: a choice where no neighborhood has 10 priced deals shows the
    short note, with no chart, tiles or error."""
    assert _ranking(deals, names, "Staten Island", "Offices").empty
    app = _open("Staten Island", "Offices")

    assert any("No data for" in i.value for i in app.info)
    assert not app.metric
    assert not app.get("plotly_chart")


@pytest.mark.parametrize("borough, type_name", CHOICES)
def test_ac19_value_filter_reconciles(engine, deals, names, borough, type_name):
    """AC-19: picking another neighborhood moves the gap and borough median
    tiles to that neighborhood, borough and property type."""
    hood = _ranking(deals, names, borough, type_name).index[-1]
    app = _open(borough, type_name, hood)

    period = deals[(deals["year"] == 2026) & deals["deal_category"].isin(TYPES[type_name])]
    borough_median = period[period["borough_id"] == BOROUGH_IDS[borough]]["price_per_sq_ft"].median()
    hood_id = _neighborhood_id(engine, hood)
    hood_median = period[period["neighborhood_id"] == hood_id]["price_per_sq_ft"].median()
    gap = (hood_median - borough_median) / borough_median * 100

    assert abs(_tile(app, "Gap") - gap) <= 0.05
    assert abs(_tile(app, "Borough median") - borough_median) <= 0.5

    unit = "lot sq ft" if type_name == "Vacant land" else "sq ft"  # spec: vacant land per lot
    in_borough = period[period["borough_id"] == BOROUGH_IDS[borough]]
    borough_deals, borough_priced = len(in_borough), int(in_borough["price_per_sq_ft"].count())
    shown = _metric(app, f"Borough median $/{unit}").delta
    base, price = shown.split(f"; {hood} is $")
    # #44: the deals behind the median are named beside the total.
    assert base == f"{borough}, {borough_deals:,} deals, {borough_priced:,} with a price per {unit}"
    assert abs(float(price.replace(",", "")) - hood_median) <= 0.5
    hood_tile = _metric(app, f"{hood} median $/{unit}")
    assert abs(float(hood_tile.value.strip("$").replace(",", "")) - hood_median) <= 0.5
    priced = int(period[period["neighborhood_id"] == hood_id]["price_per_sq_ft"].count())
    assert hood_tile.delta == f"on {priced:,} priced deals"


@pytest.mark.parametrize("borough, type_name", CHOICES)
def test_ac20_value_filter_reconciles(engine, deals, names, borough, type_name):
    """AC-20: the yearly line and the yearly deal counts follow the chosen
    neighborhood and property type."""
    hood = _ranking(deals, names, borough, type_name).index[-1]
    app = _open(borough, type_name, hood)

    hood_id = _neighborhood_id(engine, hood)
    d = deals[(deals["neighborhood_id"] == hood_id) & deals["deal_category"].isin(TYPES[type_name])]
    by_year = d.groupby("year")["price_per_sq_ft"].agg(["size", "median"])

    line = _year_line(app)
    shown = [float(v) for v in _values(line["y"])]
    assert shown == pytest.approx(list(by_year["median"]), abs=0.01)

    tables = [t.value for t in app.dataframe if {"Year", "Deals"} <= set(t.value.columns)]
    assert tables, "A table with Year and Deals columns"
    assert [int(v) for v in tables[0]["Year"]] == [int(y) for y in by_year.index]
    assert [int(v) for v in tables[0]["Deals"]] == [int(n) for n in by_year["size"]]
    unit = "lot sq ft" if type_name == "Vacant land" else "sq ft"  # spec: vacant land per lot
    medians = [float(v) for v in tables[0][f"Median $/{unit}"]]
    assert medians == pytest.approx(list(by_year["median"]), abs=0.01, nan_ok=True)

    latest = f"{hood}: ${by_year.loc[2026, 'median']:,.0f} per"
    headlines = [h.value.replace("\\", "").upper() for h in app.subheader]
    assert any(h.startswith(latest.upper()) and "IN 2026" in h for h in headlines), headlines
