"""Issue #19: the Neighborhood momentum screen (AC-6, AC-11 to AC-14).

Each test opens the app as a viewer would, picks "Neighborhood momentum" in
the sidebar, and reads what is on the screen: the note, the tiles, the ranked
bars and the neighborhood table. Every figure is compared with the
independent calculation from Issue #15 (deals rebuilt row by row from the raw
`sale` table with window functions, medians and labels worked out in pandas),
not with dashboard/metrics.py.

The figures follow spec.md as settled during #15: 40 neighborhoods qualify,
2 with no label (the Issue's text still says 41 and 3). The bars follow
design.md as changed during #19: a top-10 heating chart and a chart of every
cooling neighborhood, in place of one chart of all 40.
"""

import base64
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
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
    text = str(cell).strip().lstrip("🔥🧊 ").lower()
    return None if text in BLANK or text == NOT_ENOUGH else text


def _label(value):
    """A missing label in the independent table reads as None."""
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else value


def _table_element(app):
    """The neighborhood table as Streamlit sends it to the browser."""
    for element in app.dataframe:
        if "Neighborhood" in element.value.columns and "Direction" in element.value.columns:
            return element
    pytest.fail("No neighborhood table (Neighborhood ... Direction) on the screen")


def _blanks_read_not_enough(app) -> None:
    """An empty change cell is shown to the viewer as "Not enough deals"."""
    shown = _table_element(app).proto.placeholder
    assert shown == NOT_ENOUGH.capitalize(), f"Empty cells read {shown!r}"


def _table(app):
    """The neighborhood table, indexed by upper-case neighborhood name."""
    for element in app.dataframe:
        table = element.value
        if "Neighborhood" in table.columns and "Direction" in table.columns:
            # #23 adds a Borough column beside the neighborhood name.
            assert [c for c in table.columns if c != "Borough"] == TABLE_COLUMNS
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


def _bar_charts(app) -> list[dict]:
    """Each bar chart on the screen, in order, as {upper-case neighborhood: value}."""
    charts = []
    for element in app.get("plotly_chart"):
        bars = {}
        for trace in json.loads(element.proto.spec)["data"]:
            if trace.get("type") == "bar":
                names = [str(n).upper() for n in _values(trace["y"])]
                bars.update(zip(names, (float(v) for v in _values(trace["x"]))))
        if bars:
            charts.append(bars)
    return charts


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
    # The change cells hold numbers so they sort as numbers. Changed during
    # #42 with Darcelle Lee's approval.
    assert row["Price change"] == 64.2
    assert row["Deal change"] == 70.0

    # A name can repeat across boroughs (Sunnyside, Queens and Staten Island),
    # so each name is looked up as a list of rows. Changed during #19 with
    # Gibson Kete's approval.
    def matches(row, expected) -> bool:
        if expected["qualifies"]:
            return all(
                row[column] == round(value, 1)
                for column, value in (("Price change", expected["price_change_pct"]),
                                      ("Deal change", expected["deals_change_pct"]))
            )
        # AC-4: too few priced deals leaves the price change empty (shown as
        # "Not enough deals") and gives no label; the deal change needs only 10
        # deals in each year. Changed during #40, approved by Levi Whitener;
        # combined with #42's number cells, approved by Darcelle Lee.
        if expected["deals_change_pct"] is not None and not math.isnan(expected["deals_change_pct"]):
            deal_ok = row["Deal change"] == round(expected["deals_change_pct"], 1)
        else:
            deal_ok = pd.isna(row["Deal change"])
        return (deal_ok and pd.isna(row["Price change"])
                and _direction(row["Direction"]) is None)

    for key, expected in independent.iterrows():
        rows = table.loc[[key]]
        assert any(matches(row, expected) for _, row in rows.iterrows()), key
    _blanks_read_not_enough(screen)


def test_ac11_momentum_table_sorts_as_numbers(screen, independent):
    """AC-11, #42: sorting by Price change or Deal change puts the largest
    change first (+64.2% above +9%), because the cells hold numbers; they
    still read with a sign and a percent mark. Every change the independent
    calculation gives is expected, including the deal changes #40 shows for
    neighborhoods short of priced deals (approved by Darcelle Lee)."""
    _on_screen(screen)
    table = _table(screen)
    columns = json.loads(_table_element(screen).proto.columns or "{}")
    for column, source in (("Price change", "price_change_pct"),
                           ("Deal change", "deals_change_pct")):
        assert pd.api.types.is_numeric_dtype(table[column]), f"{column} is stored as text"
        shown = table[column].dropna().sort_values(ascending=False)
        expected = independent[source].dropna()
        assert list(shown) == sorted((round(float(v), 1) for v in expected), reverse=True)
        assert columns[column]["type_config"]["format"] == "%+.1f%%", column
    qualifying = independent[independent["qualifies"].astype(bool)]
    top = table["Price change"].astype(float).idxmax()
    assert top == qualifying["price_change_pct"].astype(float).idxmax()
    _blanks_read_not_enough(screen)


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

    # Two charts, side by side (Gibson Kete's design change during #19):
    # the 10 heating neighborhoods with the largest price rise, then every
    # cooling neighborhood.
    charts = _bar_charts(screen)
    assert len(charts) == 2, f"Expected a heating and a cooling bar chart, found {len(charts)}"
    heating_chart, cooling_chart = charts
    heating = qualifying[labels == metrics.HEATING].nlargest(10, "price_change_pct")
    cooling = qualifying[labels == metrics.COOLING]
    assert sorted(heating_chart) == sorted(heating.index), "Top 10 heating neighborhoods"
    assert sorted(cooling_chart) == sorted(cooling.index), "Every cooling neighborhood"
    for chart in (heating_chart, cooling_chart):
        for key, value in chart.items():
            assert _same_pct(value, qualifying.loc[key, "price_change_pct"]), key


def test_ac13_momentum_screen(screen):
    """AC-13: "price up on falling deals" lists Ridgewood, Astoria,
    Greenpoint, Sunset Park, Bedford Stuyvesant and Mott Haven/Port Morris,
    with their price and deal changes."""
    _on_screen(screen)
    table = _table(screen)
    rows = table[table["Direction"].map(_direction) == metrics.PRICE_UP_DEALS_DOWN]
    got = {key: (r["Price change"], r["Deal change"]) for key, r in rows.iterrows()}
    assert got == {
        "RIDGEWOOD": (32.2, -7.5),
        "ASTORIA": (21.0, -22.2),
        "GREENPOINT": (20.9, -26.3),
        "SUNSET PARK": (12.5, -16.1),
        "BEDFORD STUYVESANT": (4.2, -14.3),
        "MOTT HAVEN/PORT MORRIS": (4.2, -23.5),
    }


def test_ac14_momentum_screen(screen, independent):
    """AC-14: Midtown West has 13 deals in both years, so its deal change is
    0.0%, it shows no label in the table, and it is on neither bar chart."""
    _on_screen(screen)
    mw = independent.loc["MIDTOWN WEST"]
    assert (int(mw["deals_2025"]), int(mw["deals_2026"])) == (13, 13)
    assert bool(mw["qualifies"])

    row = _table(screen).loc["MIDTOWN WEST"]
    assert _number(row["Deal change"]) == 0
    assert pd.notna(row["Price change"])
    assert _direction(row["Direction"]) is None

    assert all("MIDTOWN WEST" not in chart for chart in _bar_charts(screen))
