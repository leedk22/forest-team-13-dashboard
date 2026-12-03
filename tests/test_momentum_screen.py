"""Issue #19: the Neighborhood momentum screen (AC-6, AC-11 to AC-14).

Each test opens the app as a viewer would, picks "Neighborhood momentum" in
the sidebar, and reads what is on the screen: the note, the tiles, the ranked
bars and the neighborhood table. Every figure is compared with the
independent calculation from Issue #15 (deals rebuilt row by row from the raw
`sale` table with window functions, medians and labels worked out in pandas),
not with dashboard/metrics.py.

The figures follow spec.md as settled during #15: 40 neighborhoods qualify,
2 with no label (the Issue's text still says 41 and 3).
"""

import base64
import json
import math
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from test_neighborhood_change import _independent_table

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"
SCREEN = "Neighborhood momentum"
TABLE_COLUMNS = ["Neighborhood", "Price change", "Deal change", "Direction"]
LABELS = (
    metrics.HEATING,
    metrics.COOLING,
    metrics.DEALS_UP_PRICE_DOWN,
    metrics.PRICE_UP_DEALS_DOWN,
)
NOT_ENOUGH = metrics.NOT_ENOUGH_DEALS
BLANK = {"", "-", "—", "no label"}


@pytest.fixture(scope="module")
def screen(engine):
    """The Neighborhood momentum screen, all boroughs and property types."""
    app = AppTest.from_file(str(APP), default_timeout=90).run()
    for radio in app.sidebar.radio:
        match = [o for o in radio.options if SCREEN in o]
        if match:
            app = radio.set_value(match[0]).run()
            break
    assert not app.exception, [e.message for e in app.exception]
    return app


@pytest.fixture(scope="module")
def independent(engine):
    """Every neighborhood's figures and label, keyed by upper-case name."""
    table = _independent_table(engine)
    table["key"] = table["neighborhood_name"].str.upper()
    return table.set_index("key")


def _on_screen(app) -> None:
    """The test is looking at the Neighborhood momentum screen."""
    titles = [t.value for t in app.title]
    assert any(SCREEN in t for t in titles), (
        f"No '{SCREEN}' screen: pick it in the sidebar menu (found titles {titles})"
    )


def _words(app) -> str:
    """All the plain text on the screen, without Markdown marks."""
    blocks = [*app.markdown, *app.caption, *app.info]
    return " ".join(b.value for b in blocks).replace("\\", "").replace("*", "")


def _number(cell) -> float:
    """The number in a table cell or tile: "+64.2%", "-7.5%", 40."""
    return float(str(cell).replace(",", "").replace("%", "").replace("+", ""))


def _direction(cell):
    """A Direction cell as one of the four labels, or None for no label."""
    if cell is None or (isinstance(cell, float) and math.isnan(cell)):
        return None
    text = str(cell).strip().lower()
    return None if text in BLANK or text == NOT_ENOUGH else text


def _label(value):
    """A missing label in the independent table reads as None."""
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else value


def _table(app):
    """The neighborhood table, indexed by upper-case neighborhood name."""
    for element in app.dataframe:
        table = element.value
        if "Neighborhood" in table.columns and "Direction" in table.columns:
            assert list(table.columns) == TABLE_COLUMNS
            table = table.copy()
            table.index = table["Neighborhood"].str.upper()
            return table
    pytest.fail("No neighborhood table (Neighborhood ... Direction) on the screen")


def _tile(app, words: str) -> float:
    """The value of the tile whose label contains these words."""
    for m in app.metric:
        if words.lower() in m.label.lower():
            return _number(m.value)
    pytest.fail(f"No tile labeled '{words}' (found {[m.label for m in app.metric]})")


def _values(series) -> list:
    """A chart's values, whether Plotly sent them as a list or packed."""
    if isinstance(series, dict):
        raw = base64.b64decode(series["bdata"])
        return np.frombuffer(raw, dtype=series["dtype"]).tolist()
    return list(series)


def _bars(app) -> dict:
    """The ranked bars as {upper-case neighborhood: (value, words on the bar)}."""
    for element in app.get("plotly_chart"):
        for trace in json.loads(element.proto.spec)["data"]:
            if trace.get("type") != "bar":
                continue
            names = [str(n) for n in _values(trace["y"])]
            values = [float(v) for v in _values(trace["x"])]
            extra = trace.get("text") or trace.get("customdata") or [""] * len(names)
            bars = {}
            for name, value, more in zip(names, values, extra):
                words = f"{name} {more}".lower()
                key = next((k for k in _keys_in(name)), name.upper())
                bars[key] = (value, words)
            return bars
    pytest.fail("No ranked bar chart of price change on the screen")


def _keys_in(name: str):
    """The neighborhood name in a bar label such as 'Astoria · heating'."""
    plain = name.upper()
    for label in LABELS:
        plain = plain.replace(label.upper(), "")
    yield plain.strip(" ·-—()").strip()


def _same_pct(shown: float, expected: float) -> bool:
    """A percent change, shown as 64.2 or as the fraction 0.642."""
    return abs(shown - expected) < 0.06 or abs(shown * 100 - expected) < 0.06


def test_ac6_momentum_note(screen):
    """AC-6: the screen says how a real sale is counted and that the data
    cannot show rents or returns."""
    _on_screen(screen)
    words = _words(screen)
    assert "How we count a real sale" in words
    assert "$10,000" in words
    assert "whole buildings and land" in words
    assert "one deal counted once" in words
    assert "cannot show rents or returns" in words


def test_ac11_momentum_screen(screen, independent):
    """AC-11: Upper West Side (59-79) shows +64.2% in price ($566.56 to
    $930.17) and +70.0% in deals (10 to 17); every row of the table matches
    the independent calculation."""
    _on_screen(screen)
    uws = independent.loc["UPPER WEST SIDE (59-79)"]
    assert (round(uws["median_2025"], 2), round(uws["median_2026"], 2)) == (566.56, 930.17)
    assert (int(uws["deals_2025"]), int(uws["deals_2026"])) == (10, 17)

    table = _table(screen)
    assert sorted(table.index) == sorted(independent.index)
    row = table.loc["UPPER WEST SIDE (59-79)"]
    assert str(row["Price change"]) == "+64.2%"
    assert str(row["Deal change"]) == "+70.0%"

    for key, expected in independent.iterrows():
        row = table.loc[key]
        if expected["qualifies"]:
            for column, value in (("Price change", expected["price_change_pct"]),
                                  ("Deal change", expected["deals_change_pct"])):
                assert str(row[column]).endswith("%"), (key, column)
                assert _number(row[column]) == round(value, 1), (key, column)
        else:
            # AC-4: fewer than 10 deals reads "not enough deals", no label.
            for column in ("Price change", "Deal change"):
                assert str(row[column]).lower() == NOT_ENOUGH, (key, column)
            assert _direction(row["Direction"]) is None, key


def test_ac12_momentum_screen(screen, independent):
    """AC-12: 40 neighborhoods qualify: 18 heating, 6 cooling, 8 deals up on
    falling price, 6 price up on falling deals, 2 with no label (Midtown West
    and Morrisania/Longwood). The tiles, the bars and the table agree."""
    _on_screen(screen)
    qualifying = independent[independent["qualifies"].astype(bool)]
    labels = qualifying["label"].map(_label)
    counts = {label: int((labels == label).sum()) for label in LABELS}
    assert len(qualifying) == 40
    assert counts == {
        metrics.HEATING: 18,
        metrics.COOLING: 6,
        metrics.DEALS_UP_PRICE_DOWN: 8,
        metrics.PRICE_UP_DEALS_DOWN: 6,
    }
    assert sorted(qualifying[labels.isna()].index) == ["MIDTOWN WEST", "MORRISANIA/LONGWOOD"]

    assert _tile(screen, "Heating") == 18
    assert _tile(screen, "Cooling") == 6
    assert _tile(screen, "enough deals") == 40

    table = _table(screen)
    shown = table["Direction"].map(_direction)
    assert {label: int((shown == label).sum()) for label in LABELS} == counts

    bars = _bars(screen)
    assert sorted(bars) == sorted(qualifying.index), "One bar per qualifying neighborhood"
    for key, (value, words) in bars.items():
        expected = qualifying.loc[key]
        assert _same_pct(value, expected["price_change_pct"]), key
        label = _label(expected["label"])
        if label is None:
            assert not any(l in words for l in LABELS), f"{key} should carry no label"
        else:
            assert label in words, f"{key} bar should say '{label}'"


def test_ac13_momentum_screen(screen):
    """AC-13: "price up on falling deals" lists Ridgewood, Astoria,
    Greenpoint, Sunset Park, Bedford Stuyvesant and Mott Haven/Port Morris,
    with their price and deal changes."""
    _on_screen(screen)
    table = _table(screen)
    rows = table[table["Direction"].map(_direction) == metrics.PRICE_UP_DEALS_DOWN]
    got = {key: (str(r["Price change"]), str(r["Deal change"])) for key, r in rows.iterrows()}
    assert got == {
        "RIDGEWOOD": ("+32.2%", "-7.5%"),
        "ASTORIA": ("+21.0%", "-22.2%"),
        "GREENPOINT": ("+20.9%", "-26.3%"),
        "SUNSET PARK": ("+12.5%", "-16.1%"),
        "BEDFORD STUYVESANT": ("+4.2%", "-14.3%"),
        "MOTT HAVEN/PORT MORRIS": ("+4.2%", "-23.5%"),
    }


def test_ac14_momentum_screen(screen, independent):
    """AC-14: Midtown West has 13 deals in both years, so its deal change is
    0.0% and it shows no label, on the table and on its bar."""
    _on_screen(screen)
    mw = independent.loc["MIDTOWN WEST"]
    assert (int(mw["deals_2025"]), int(mw["deals_2026"])) == (13, 13)
    assert bool(mw["qualifies"])

    row = _table(screen).loc["MIDTOWN WEST"]
    assert _number(row["Deal change"]) == 0
    assert str(row["Price change"]).lower() != NOT_ENOUGH
    assert _direction(row["Direction"]) is None

    value, words = _bars(screen)["MIDTOWN WEST"]
    assert not any(label in words for label in LABELS)
