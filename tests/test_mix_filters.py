"""Issue #24: the Property mix filters (AC-4, AC-15 sorting, AC-17).

Each test opens the app as a viewer would, picks "Property mix", sets the
Borough filter in the sidebar or the Year and Compare with dropdowns on the
pie, and reads the screen. Every figure is compared with the independent
calculation from Issue #16 (deals rebuilt row by row with window functions,
medians and shares in pandas), not with dashboard/metrics.py.

The share figures follow spec.md; the Issue's text still has older ones.
Thin groups in the data (Jan-Sep 2025 vs 2026): Staten Island elevator
buildings (1 and 0 deals) and warehouses (6 and 8), Manhattan warehouses
(3 and 2).
"""

import json
import re

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from test_mix_screen import APP, SCREEN, _amount, _is_percent, _on_screen, _table, _traces
from test_momentum_screen import NOT_ENOUGH, _values
from test_property_type_change import TYPES, _independent_change, _independent_shares, _label

ALL_BOROUGHS = "All"
BOROUGH_IDS = {"Manhattan": 1, "Bronx": 2, "Brooklyn": 3, "Queens": 4, "Staten Island": 5}
THIN = {  # borough: types with "not enough deals" for both changes
    "Staten Island": {"Elevator buildings", "Warehouses"},
    "Manhattan": {"Warehouses"},
}
YEARS = (2023, 2024, 2025, 2026)
SPEC_SHARES = {  # spec.md AC-17: type -> shares for 2023 / 2024 / 2025 / 2026
    "Walk-ups": (59.5, 54.9, 56.7, 57.8),
    "Vacant land": (22.4, 25.8, 23.4, 18.4),
    "Elevator buildings": (5.0, 6.4, 7.2, 8.9),
}


def _box(boxes, label: str):
    found = [b for b in boxes if b.label == label]
    assert len(found) == 1, f"No '{label}' dropdown (found {[b.label for b in boxes]})"
    return found[0]


def _choose(app, box, choice):
    """Set a dropdown to the option that reads as `choice`."""
    match = [o for o in box.options if str(o) == str(choice)]
    assert match, f"'{box.label}' has no option {choice} (options {box.options})"
    if str(box.value) != str(choice):
        app = box.set_value(match[0]).run()
    return app


@pytest.fixture(scope="module")
def open_mix():
    """The Property mix screen for a borough, pie year and comparison year,
    opened once each."""
    opened = {}

    def open_with(borough=ALL_BOROUGHS, year=2026, compare=None) -> AppTest:
        key = (borough, year, compare)
        if key not in opened:
            app = AppTest.from_file(str(APP), default_timeout=90).run()
            for radio in app.sidebar.radio:
                match = [o for o in radio.options if SCREEN in o]
                if match:
                    app = radio.set_value(match[0]).run()
                    break
            _on_screen(app)
            box = _box(app.sidebar.selectbox, "Borough")
            assert box.options[0] == ALL_BOROUGHS and box.value == ALL_BOROUGHS
            assert sorted(box.options[1:]) == sorted(BOROUGH_IDS), box.options
            app = _choose(app, box, borough)
            app = _choose(app, _box(app.selectbox, "Year"), year)
            app = _choose(app, _box(app.selectbox, "Compare with"),
                          "None" if compare is None else compare)
            assert not app.exception, [e.message for e in app.exception]
            opened[key] = app
        return opened[key]

    return open_with


def _empty(cell) -> bool:
    return cell is None or (isinstance(cell, float) and pd.isna(cell)) or str(cell).strip() in ("", "None", "nan")


def test_ac4_mix_filter(open_mix, engine):
    """AC-4 with the Borough filter: a type with fewer than 10 deals in either
    year shows "not enough deals" for its changes and no Direction label; every
    other figure matches the independent calculation for that borough."""
    for borough, thin in THIN.items():
        app = open_mix(borough)
        table = _table(app)
        own = _independent_change(engine, BOROUGH_IDS[borough]).set_index("property_type")
        assert sorted(table.index) == sorted(TYPES), borough
        assert set(own[own["price_change_pct"].isna()].index) == thin, borough
        assert set(own[own["deals_change_pct"].isna()].index) == thin, borough
        for name in TYPES:
            row, exp = table.loc[name], own.loc[name]
            where = (borough, name)
            assert _amount(row["Deals 2025"]) == exp["deals_2025"], where
            assert _amount(row["Deals 2026"]) == exp["deals_2026"], where
            for column, key in (("Price change", "price_change_pct"),
                                ("Deal change", "deals_change_pct")):
                if pd.isna(exp[key]):
                    assert _empty(row[column]), (where, column, row[column])
                else:
                    assert _is_percent(row[column], exp[key]), (where, column)
            if name in thin:
                assert _empty(row["Direction"]), (where, row["Direction"])
            else:
                assert str(row["Direction"]).strip().lstrip("🔥🧊 ").lower() == _label(exp["label"]), where
        (element,) = [d for d in app.dataframe if "Direction" in d.value.columns]
        assert element.proto.placeholder == NOT_ENOUGH.capitalize(), borough


def test_ac15_mix_table_sorts_with_borough_filter(open_mix, engine):
    """AC-15, #48, asked for on #24: with Staten Island picked, sorting by
    Price change or Deal change still puts the largest change first, the
    "not enough deals" cells are empty numbers (so they sort to the end, not
    in among the figures as text) and still read "Not enough deals"."""
    app = open_mix("Staten Island")
    table = _table(app)
    own = _independent_change(engine, BOROUGH_IDS["Staten Island"]).set_index("property_type")
    (element,) = [d for d in app.dataframe if "Direction" in d.value.columns]
    columns = json.loads(element.proto.columns or "{}")
    for column, source in (("Price change", "price_change_pct"),
                           ("Deal change", "deals_change_pct")):
        assert pd.api.types.is_numeric_dtype(table[column]), f"{column} is stored as text"
        assert set(table[table[column].isna()].index) == THIN["Staten Island"], column
        expected = own[source].dropna().sort_values(ascending=False)
        shown = table[column].dropna().sort_values(ascending=False)
        assert list(shown.index) == list(expected.index), column
        assert list(shown) == [round(float(v), 1) for v in expected], column
        assert columns[column]["type_config"]["format"] == "%+.1f%%", column
    assert element.proto.placeholder == NOT_ENOUGH.capitalize()


def _pie(app) -> tuple[dict[str, float], dict[str, str]]:
    """The pie as ({type: share %}, {type: words on its slice})."""
    (pie,) = _traces(app, "pie")
    labels = [str(n) for n in _values(pie["labels"])]
    values = [float(v) for v in _values(pie["values"])]
    text = pie.get("text")
    texts = [""] * len(labels) if text is None else (
        [text] * len(labels) if isinstance(text, str) else [str(t) for t in _values(text)])
    shares, words = {}, {}
    for label, value, extra in zip(labels, values, texts):
        for name in TYPES:
            if label.startswith(name):
                shares[name] = value / sum(values) * 100
                words[name] = f"{label} {extra}"
    assert sorted(shares) == sorted(TYPES), labels
    return shares, words


def test_ac17_year_choice_reconciles(open_mix, engine):
    """AC-17 with the Year dropdown: for each of 2023-2026 the pie shows each
    type's share of that year's Jan-Sep deals, matching the independent count
    and spec.md, and the five shares add up to 100%. The dropdown starts on
    2026 and Compare with on None."""
    app = open_mix()
    year_box = _box(app.selectbox, "Year")
    assert [str(o) for o in year_box.options] == [str(y) for y in YEARS]
    assert str(year_box.value) == "2026"
    assert str(_box(app.selectbox, "Compare with").value) == "None"
    for i, year in enumerate(YEARS):
        shares, words = _pie(open_mix(year=year))
        own = _independent_shares(engine, year).set_index("property_type")["share_pct"]
        for name in TYPES:
            assert abs(shares[name] - own[name]) < 0.01, (year, name)
            assert "pts" not in words[name], (year, name, "no change shown without a comparison")
        for name, spec in SPEC_SHARES.items():
            assert round(shares[name], 1) == spec[i], (year, name)
        assert round(sum(shares.values()), 1) == 100.0, year


def _comparison_table(app) -> pd.DataFrame:
    """The table under the pie: type | other year | this year | change in points."""
    for element in app.dataframe:
        table = element.value
        if any("point" in str(c).lower() for c in table.columns):
            assert len(table.columns) == 4, list(table.columns)
            table = table.copy()
            table.index = [str(v) for v in table.iloc[:, 0]]
            return table
    pytest.fail("No comparison table (type | other year | this year | change in points)")


def _number(cell) -> float:
    """The number in a cell, as 57.8, "57.8%", "+1.1", "1.1 pts" or "▼ 1.1 pts"."""
    if not isinstance(cell, str):
        return float(cell)
    value = float(re.search(r"-?\d+(?:\.\d+)?", cell.replace(",", "")).group())
    return -abs(value) if "▼" in cell else value


def _arrow(points: float) -> str:
    rounded = round(points, 1)
    mark = "▲" if rounded > 0 else "▼" if rounded < 0 else "–"
    return f"{mark} {abs(rounded):.1f} pts"


def test_ac17_share_change_filter_reconciles(open_mix, engine):
    """AC-17 / spec Change in share, with Compare with: the table and the pie
    slices show each type's change in share in points (walk-ups 2026 vs 2025:
    57.8% minus 56.7% is ▲ 1.1 pts), matching the independent shares, for
    2026 vs 2025 and 2024 vs 2023."""
    for year, compare in ((2026, 2025), (2024, 2023)):
        app = open_mix(year=year, compare=compare)
        now = _independent_shares(engine, year).set_index("property_type")["share_pct"]
        before = _independent_shares(engine, compare).set_index("property_type")["share_pct"]
        table = _comparison_table(app)
        assert sorted(table.index) == sorted(TYPES), (year, compare)
        assert str(compare) in str(table.columns[1]) and str(year) in str(table.columns[2])
        _, words = _pie(app)
        for name in TYPES:
            where = (year, compare, name)
            change = now[name] - before[name]
            assert abs(_number(table.loc[name].iloc[1]) - before[name]) <= 0.051, where
            assert abs(_number(table.loc[name].iloc[2]) - now[name]) <= 0.051, where
            assert abs(_number(table.loc[name].iloc[3]) - change) <= 0.051, where
            assert _arrow(change) in words[name], (where, words[name])
        assert abs(sum(now[n] - before[n] for n in TYPES)) < 0.01
    assert _arrow(57.8 - 56.7) == "▲ 1.1 pts"
