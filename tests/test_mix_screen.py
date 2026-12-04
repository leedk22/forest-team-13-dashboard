"""Issue #20: the Property mix screen (AC-6, AC-15, AC-16, AC-17).

Each test opens the app as a viewer would, picks "Property mix" in the
sidebar and reads what is on the screen. Every figure is compared with the
independent calculation from Issue #16 (deals rebuilt row by row from the raw
`sale` table with window functions, medians and shares worked out in pandas),
not with dashboard/metrics.py.

The figures follow spec.md; the Issue's text still has older counts.

Design Lead decision (Noah Sanders, #20): a small table under the price change
bars shows each type's prices, deal counts and direction. Its columns are
TABLE_COLUMNS below. The Year and Compare with dropdowns come with #24, so
this screen's pie shows 2026.
"""

import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from test_momentum_screen import NOT_ENOUGH, _number, _values, _words
from test_property_type_change import TYPES, _independent_change, _independent_shares

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"
SCREEN = "Property mix"
TABLE_COLUMNS = [
    "Property type", "$/sq ft 2025", "$/sq ft 2026", "Price change",
    "Deals 2025", "Deals 2026", "Deal change", "Direction",
]
HEATING = "heating"
PRICE_UP = "price up on falling deals"


@pytest.fixture(scope="module")
def screen(engine):
    """The Property mix screen, all boroughs."""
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
    """Each type's 2025 and 2026 figures and label, keyed by type name."""
    return _independent_change(engine).set_index("property_type")


@pytest.fixture(scope="module")
def shares_2026(engine):
    return _independent_shares(engine, 2026).set_index("property_type")["share_pct"]


def _on_screen(app) -> None:
    titles = [t.value for t in app.title]
    assert any(SCREEN in t for t in titles), (
        f"No '{SCREEN}' screen: pick it in the sidebar menu (found titles {titles})"
    )


def _table(app):
    """The property type table, indexed by type name."""
    for element in app.dataframe:
        table = element.value
        if "Property type" in table.columns and "Direction" in table.columns:
            assert list(table.columns) == TABLE_COLUMNS
            table = table.copy()
            table.index = table["Property type"]
            return table
    pytest.fail("No property type table (Property type ... Direction) on the screen")


def _amount(cell) -> float:
    return _number(str(cell).replace("$", ""))


def _is_percent(cell, percent: float) -> bool:
    """A change cell holding this percent, as "+4.3%", 4.3 or 0.043."""
    value = _number(cell)
    if isinstance(cell, str):
        return abs(value - percent) <= 0.051
    return abs(value - percent) <= 0.051 or abs(value * 100 - percent) <= 0.051


def _traces(app, kind: str) -> list[dict]:
    found = [
        trace for element in app.get("plotly_chart")
        for trace in json.loads(element.proto.spec)["data"]
        if trace.get("type") == kind
    ]
    if not found:
        pytest.fail(f"No {kind} chart on the screen")
    return found


def _bars(app) -> dict[str, tuple[float, str]]:
    """The price change bars as {type: (change as a fraction, words on the bar)}."""
    bars = {}
    for trace in _traces(app, "bar"):
        names = [str(n) for n in _values(trace["y"])]
        values = [float(v) for v in _values(trace["x"])]
        text = trace.get("text")
        for i, (name, value) in enumerate(zip(names, values)):
            words = name
            if text is not None:
                words += " " + str(text if isinstance(text, str) else _values(text)[i])
            for kind in TYPES:
                if name.startswith(kind):
                    bars[kind] = (value, words.lower())
    return bars


def _metric(app, words: str):
    for m in app.metric:
        if words.lower() in m.label.lower():
            return m
    pytest.fail(f"No tile labeled '{words}' (found {[m.label for m in app.metric]})")


def test_ac6_mix_note(screen):
    """AC-6: the screen says how a real sale is counted and that the data
    cannot show rents or returns."""
    _on_screen(screen)
    words = _words(screen)
    assert "How we count a real sale" in words
    assert "$10,000" in words
    assert "whole buildings and land" in words
    assert "one deal counted once" in words
    assert "cannot show rents or returns" in words


def test_ac15_mix_screen(screen, independent):
    """AC-15: all boroughs, Jan-Sep 2026 vs 2025: the table shows each type's
    median price per square foot and deals, and the bars show the price change."""
    _on_screen(screen)
    expected = {  # type: (median 2025, median 2026, price %, deals 2025, deals 2026, deals %)
        "Walk-ups": (359.60, 375.12, 4.3, 1122, 1232, 9.8),
        "Elevator buildings": (152.78, 162.48, 6.3, 142, 190, 33.8),
        "Offices": (443.31, 496.09, 11.9, 165, 184, 11.5),
        "Warehouses": (443.83, 476.98, 7.5, 86, 132, 53.5),
        "Vacant land": (226.91, 255.88, 12.8, 464, 393, -15.3),
    }
    table = _table(screen)
    assert sorted(table.index) == sorted(TYPES)
    bars = _bars(screen)
    assert sorted(bars) == sorted(TYPES)

    for name, (m25, m26, price_pct, d25, d26, deals_pct) in expected.items():
        row, own = table.loc[name], independent.loc[name]
        for column, key, figure in (("$/sq ft 2025", "median_2025", m25),
                                    ("$/sq ft 2026", "median_2026", m26)):
            assert abs(_amount(row[column]) - own[key]) <= 0.0051, (name, column)
            assert abs(_amount(row[column]) - figure) <= 0.0051, (name, column)
        assert _amount(row["Deals 2025"]) == own["deals_2025"] == d25, name
        assert _amount(row["Deals 2026"]) == own["deals_2026"] == d26, name
        assert round(own["price_change_pct"], 1) == price_pct, name
        assert round(own["deals_change_pct"], 1) == deals_pct, name
        assert _is_percent(row["Price change"], own["price_change_pct"]), name
        assert _is_percent(row["Deal change"], own["deals_change_pct"]), name
        assert abs(bars[name][0] * 100 - own["price_change_pct"]) < 0.01, name

    words = " ".join([_words(screen), *(s.value for s in screen.subheader)]).lower()
    assert "lot square foot" in words, "vacant land must be labeled per lot square foot"


def test_ac16_mix_screen(screen, independent):
    """AC-16: walk-ups, elevator buildings, offices and warehouses read
    "heating" and vacant land "price up on falling deals", in the table and on
    the bars; the takeaway and tiles count them."""
    _on_screen(screen)
    expected = {name: HEATING for name in TYPES}
    expected["Vacant land"] = PRICE_UP
    table = _table(screen)
    bars = _bars(screen)
    for name, label in expected.items():
        assert independent.loc[name, "label"] == label, name
        assert str(table.loc[name, "Direction"]).strip().lstrip("🔥🧊 ").lower() == label, name
        assert label in bars[name][1], (name, bars[name][1])

    assert "four of five property types are heating" in _words(screen).lower()
    gaining = int((independent["label"] == HEATING).sum())
    losing = int((independent["label"] == "cooling").sum())
    assert (gaining, losing) == (4, 0)
    assert _number(_metric(screen, "gaining").value) == gaining
    assert _number(_metric(screen, "losing steam").value) == losing


def test_ac17_mix_screen(screen, shares_2026):
    """AC-17: the pie shows each type's share of Jan-Sep 2026 deals (walk-ups
    57.8%, vacant land 18.4%, elevator buildings 8.9%), the five adding to
    100%, and a tile names the largest share. 2023-2025 come on screen with
    the Year dropdown (#24)."""
    _on_screen(screen)
    (pie,) = _traces(screen, "pie")
    values = [float(v) for v in _values(pie["values"])]
    labels = [str(n) for n in _values(pie["labels"])]
    assert sorted(labels) == sorted(TYPES)
    shares = {n: v / sum(values) * 100 for n, v in zip(labels, values)}
    for name in TYPES:
        assert abs(shares[name] - shares_2026[name]) < 0.01, name
    for name, share in (("Walk-ups", 57.8), ("Vacant land", 18.4),
                        ("Elevator buildings", 8.9)):
        assert round(shares[name], 1) == share, name
    assert round(float(shares_2026.sum()), 1) == 100.0
    assert "percent" in pie.get("texttemplate", "") + pie.get("textinfo", "")

    largest = _metric(screen, "largest share")
    assert round(_number(largest.value), 1) == round(float(shares_2026.max()), 1) == 57.8
    assert shares_2026.idxmax() == "Walk-ups"
    assert "walk-ups" in f"{largest.label} {largest.delta}".lower()


# Added after the review of #46 (finding 2), approved by Noah Sanders (Design
# Lead): the figures in the section headlines, the pie caption's deal total,
# the tile's 2025 comparison and the vacant land label in the price section.


def _headline(app, words: str) -> str:
    found = [s.value for s in app.subheader if words in s.value]
    assert len(found) == 1, (words, [s.value for s in app.subheader])
    return found[0].replace("\\", "")


def _caption(app, words: str) -> str:
    found = [c.value for c in app.caption if words in c.value]
    assert len(found) == 1, (words, [c.value for c in app.caption])
    return found[0]


def test_ac15_price_headline_and_unit(screen, independent):
    """AC-15: the price section's headline gives vacant land's price rise and
    deal fall, and its own caption says vacant land is per lot square foot."""
    _on_screen(screen)
    land = independent.loc["Vacant land"]
    assert independent["price_change_pct"].idxmax() == "Vacant land"
    assert _headline(screen, "in price") == (
        f"Vacant land rose most in price, +{land['price_change_pct']:.1f}%, "
        f"while its deals fell {abs(land['deals_change_pct']):.1f}%")
    assert "lot square foot" in _caption(screen, "Change in median price")


def test_ac17_mix_headline_total_and_comparison(screen, engine, shares_2026):
    """AC-17: the pie's headline and deal total, and the largest share tile's
    2025 comparison."""
    _on_screen(screen)
    assert _headline(screen, "of 2026 deals") == (
        f"Walk-ups are {shares_2026['Walk-ups']:.1f}% of 2026 deals; "
        f"vacant land is {shares_2026['Vacant land']:.1f}%")
    total = int(_independent_shares(engine, 2026)["deals"].sum())
    assert f"{total:,} deals" in _caption(screen, "Share of deals by property type")
    before = _independent_shares(engine, 2025).set_index("property_type")["share_pct"]
    assert round(float(before["Walk-ups"]), 1) == 56.7
    assert _metric(screen, "largest share").delta == (
        f"Walk-ups; {before['Walk-ups']:.1f}% in 2025")


def test_ac15_mix_table_sorts_as_numbers(screen, independent):
    """AC-15, #48: sorting by Price change or Deal change puts the largest
    change first (+12.8% above +7.5%), because the cells hold numbers; they
    still read with a sign and a percent mark, and an empty cell reads "Not
    enough deals"."""
    _on_screen(screen)
    table = _table(screen)
    (element,) = [d for d in screen.dataframe if "Property type" in d.value.columns
                  and "Direction" in d.value.columns]
    columns = json.loads(element.proto.columns or "{}")
    for column, source in (("Price change", "price_change_pct"),
                           ("Deal change", "deals_change_pct")):
        assert pd.api.types.is_numeric_dtype(table[column]), f"{column} is stored as text"
        expected = independent[source].dropna().sort_values(ascending=False)
        shown = table[column].dropna().sort_values(ascending=False)
        assert list(shown.index) == list(expected.index), column
        assert list(shown) == [round(float(v), 1) for v in expected], column
        assert columns[column]["type_config"]["format"] == "%+.1f%%", column
    assert element.proto.placeholder == NOT_ENOUGH.capitalize()

