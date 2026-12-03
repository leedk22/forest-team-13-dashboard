"""Issue #21: the Best value screen (AC-6, AC-18, AC-19, AC-20).

Each test opens the app as a viewer would, picks "Best value" in the sidebar,
chooses Brooklyn, Walk-ups and Crown Heights, and reads what is on the screen:
the note, the tiles, the ranked bars and the yearly line. Every figure is
compared with the independent calculation from Issue #17 (deals rebuilt row by
row from the raw `sale` table with window functions, medians worked out in
pandas), not with dashboard/metrics.py.

The figures follow spec.md as settled during #17 (approved by the Spec Lead,
Bennett Sturgill): Crown Heights first at 4,034 sq ft per $1 million
($247.87), gap -39.2%, 2023 and 2024 at $333.24 on 36 deals and $229.81 on
26. The Issue's text still has the older 4,084, -39.9%, $339.09 / 35 and
$231.11 / 25.
"""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from test_best_value import BROOKLYN, WALKUPS, _independent_deals, _neighborhood_id
from test_momentum_screen import _number, _values, _words

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"
SCREEN = "Best value"
CHOICES = (("Borough", "Brooklyn"), ("Property type", "Walk-ups"),
           ("Neighborhood", "Crown Heights"))
YEARS = [2023, 2024, 2025, 2026]


@pytest.fixture(scope="module")
def screen(engine):
    """The Best value screen with Brooklyn, Walk-ups and Crown Heights chosen."""
    app = AppTest.from_file(str(APP), default_timeout=90).run()
    picked = False
    for radio in app.sidebar.radio:
        match = [o for o in radio.options if SCREEN in o]
        if match:
            app = radio.set_value(match[0]).run()
            picked = True
            break
    assert picked, f"No '{SCREEN}' screen in the sidebar menu"
    assert not app.exception, [e.message for e in app.exception]
    for label, choice in CHOICES:
        boxes = [b for b in app.sidebar.selectbox if b.label == label]
        assert boxes, f"No '{label}' dropdown in the sidebar"
        options = [o for o in boxes[0].options if str(o).upper() == choice.upper()]
        assert options, f"'{choice}' is not an option under '{label}': {boxes[0].options}"
        app = boxes[0].set_value(options[0]).run()
        assert not app.exception, [e.message for e in app.exception]
    return app


@pytest.fixture(scope="module")
def deals(engine):
    return _independent_deals(engine)


@pytest.fixture(scope="module")
def ranking(deals):
    """Brooklyn walk-ups, Jan-Sep 2026: neighborhoods with at least 10 priced
    deals, keyed by upper-case name, most space per $1 million first."""
    d = deals[(deals["year"] == 2026) & (deals["borough_id"] == BROOKLYN)
              & deals["deal_category"].isin(WALKUPS)]
    priced = d.dropna(subset=["price_per_sq_ft"]).groupby("neighborhood_id")["price_per_sq_ft"]
    ind = pd.DataFrame({"priced_deals": priced.size(), "median": priced.median()})
    ind = ind[ind["priced_deals"] >= 10]
    ind["sq_ft_per_million"] = 1_000_000 / ind["median"]
    return ind.sort_values("sq_ft_per_million", ascending=False)


def _on_screen(app) -> None:
    titles = [t.value for t in app.title]
    assert any(SCREEN in t for t in titles), (
        f"No '{SCREEN}' screen: pick it in the sidebar menu (found titles {titles})"
    )


def _tile(app, words: str) -> float:
    for m in app.metric:
        if words.lower() in m.label.lower():
            return _number(str(m.value).replace("$", ""))
    pytest.fail(f"No tile labeled '{words}' (found {[m.label for m in app.metric]})")


def _traces(app) -> list[dict]:
    return [trace for element in app.get("plotly_chart")
            for trace in json.loads(element.proto.spec)["data"]]


def _points(series) -> list:
    """A trace's per-point values, unpacking 2-D packed arrays (customdata)."""
    if isinstance(series, dict) and "shape" in series:
        flat = np.array(_values(series))
        return flat.reshape([int(n) for n in str(series["shape"]).split(",")]).tolist()
    return _values(series)


def _bars(app) -> dict[str, float]:
    """The ranked bars as {upper-case neighborhood: sq ft per $1 million}."""
    bars = {}
    for trace in _traces(app):
        if trace.get("type") == "bar":
            names, values = ("y", "x") if trace.get("orientation") == "h" else ("x", "y")
            bars.update(zip((str(n).upper() for n in _values(trace[names])),
                            (float(v) for v in _values(trace[values]))))
    if not bars:
        pytest.fail("No ranked bar chart on the screen")
    return bars


def _year_line(app) -> dict:
    """The line trace whose x axis is 2023-2026."""
    for trace in _traces(app):
        if trace.get("type") in ("scatter", "scattergl") and "x" in trace:
            years = [int(str(x)[:4]) for x in _values(trace["x"])]
            if years == YEARS:
                return trace
    pytest.fail("No line of price per square foot by year, 2023 to 2026")


def _rounded(value):
    """Floats in chart data rounded to the cent, so 247.8712 reads 247.87."""
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, list):
        return [_rounded(v) for v in value]
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    return value


def _everything(app) -> str:
    """All the words, tiles and chart data (text, hovers, points) on the screen."""
    tiles = " ".join(f"{m.label} {m.value}" for m in app.metric)
    charts = []
    for trace in _traces(app):
        for key in ("x", "y", "text", "hovertext", "customdata"):
            if key in trace:
                charts.append(json.dumps(_rounded(_points(trace[key]))))
        charts.append(str(trace.get("hovertemplate", "")))
    tables = " ".join(t.value.to_string() for t in app.dataframe)
    return " ".join([_words(app), tiles, *charts, tables])


def _shows_money(app, amount: float) -> bool:
    text = _everything(app).replace(",", "")
    return f"{amount:.2f}" in text


def test_ac6_value_note(screen):
    """AC-6: the screen says how a real sale is counted and that the data
    cannot show rents or returns."""
    _on_screen(screen)
    words = _words(screen)
    assert "How we count a real sale" in words
    assert "$10,000" in words
    assert "whole buildings and land" in words
    assert "one deal counted once" in words
    assert "cannot show rents or returns" in words


def test_ac18_value_screen(engine, screen, ranking):
    """AC-18: Brooklyn walk-ups, Jan-Sep 2026: 20 neighborhoods qualify; Crown
    Heights is first at 4,034 sq ft per $1 million ($247.87 per square foot)
    and Carroll Gardens is last at 804 ($1,243.37)."""
    _on_screen(screen)
    names = read_names(engine)
    expected = ranking.rename(index=names)
    assert len(expected) == 20
    assert (expected.index[0], expected.index[-1]) == ("CROWN HEIGHTS", "CARROLL GARDENS")

    bars = _bars(screen)
    assert sorted(bars) == sorted(expected.index), "The 20 qualifying neighborhoods"
    for name, value in bars.items():
        assert abs(value - expected.loc[name, "sq_ft_per_million"]) < 0.5, name
    assert max(bars, key=bars.get) == "CROWN HEIGHTS"
    assert min(bars, key=bars.get) == "CARROLL GARDENS"
    assert round(bars["CROWN HEIGHTS"]) == 4034
    assert round(bars["CARROLL GARDENS"]) == 804

    assert round(_tile(screen, "per $1")) == 4034
    assert "Crown Heights".upper() in _words(screen).upper(), "The takeaway names the winner"
    assert _shows_money(screen, 247.87), "Crown Heights' $247.87 per square foot"
    assert _shows_money(screen, 1243.37), "Carroll Gardens' $1,243.37 per square foot"


def read_names(engine) -> dict[int, str]:
    """Neighborhood id to upper-case name."""
    from dashboard import metrics
    table = metrics.read_sql(engine, "SELECT neighborhood_id, neighborhood_name FROM neighborhood")
    return dict(zip(table["neighborhood_id"].astype(int), table["neighborhood_name"].str.upper()))


def test_ac19_value_screen(engine, screen, deals):
    """AC-19: Crown Heights walk-ups against the Brooklyn walk-up median of
    $407.42 (578 deals): the gap is -39.2%."""
    _on_screen(screen)
    crown_heights = _neighborhood_id(engine, "Crown Heights")
    walkups = deals[(deals["year"] == 2026) & deals["deal_category"].isin(WALKUPS)]
    borough = walkups[walkups["borough_id"] == BROOKLYN]
    hood = walkups[walkups["neighborhood_id"] == crown_heights]
    borough_median = borough["price_per_sq_ft"].median()
    hood_median = hood["price_per_sq_ft"].median()
    gap = (hood_median - borough_median) / borough_median * 100
    assert (len(borough), round(borough_median, 2), round(gap, 1)) == (578, 407.42, -39.2)

    # The tile shows whole dollars (design.md, Numbers); the exact $407.42 is
    # proved above. Locked-test change approved by Gibson Kete in PR #39.
    assert round(_tile(screen, "Borough median")) == round(borough_median) == 407
    assert round(_tile(screen, "Gap"), 1) == round(gap, 1) == -39.2
    assert re.search(r"\b578\b", _everything(screen)), "The 578 Brooklyn walk-up deals"


def test_ac20_value_screen(engine, screen, deals):
    """AC-20: Crown Heights walk-ups, median price per square foot $333.24 /
    $229.81 / $313.95 / $247.87 for 2023-2026, on 36 / 26 / 29 / 38 deals."""
    _on_screen(screen)
    crown_heights = _neighborhood_id(engine, "Crown Heights")
    d = deals[(deals["neighborhood_id"] == crown_heights) & deals["deal_category"].isin(WALKUPS)]
    by_year = d.groupby("year").agg(deals=("price_per_sq_ft", "size"),
                                    median=("price_per_sq_ft", "median")).loc[YEARS]
    assert [round(v, 2) for v in by_year["median"]] == [333.24, 229.81, 313.95, 247.87]
    assert list(by_year["deals"]) == [36, 26, 29, 38]

    line = _year_line(screen)
    shown = [round(float(v), 2) for v in _values(line["y"])]
    assert shown == [round(v, 2) for v in by_year["median"]]

    # Each year's deal count rides on its point (hover or label), or sits in
    # a table with a Year column and a deals column.
    points = list(zip(*[_points(line[k]) for k in ("customdata", "text", "hovertext")
                        if k in line]))
    on_points = len(points) == 4 and all(
        re.search(rf"\b{n}\b", json.dumps(p)) for p, n in zip(points, by_year["deals"])
    )
    in_table = any(
        "Year" in t.value.columns
        and any("deal" in str(c).lower() for c in t.value.columns)
        and [int(v) for v in t.value[[c for c in t.value.columns if "deal" in str(c).lower()][0]]]
        == list(by_year["deals"])
        for t in screen.dataframe
    )
    assert on_points or in_table, "Each year's deal count: 36 / 26 / 29 / 38"
