"""Issue #23: borough and property type filters on the Neighborhood momentum
screen (AC-4).

Each test opens the app as a viewer would, picks a borough and a property type
in the sidebar, and reads the tiles, the ranked bars and the table. Every
figure is compared with an independent SQL query that builds deals with window
functions instead of the GROUP BY in dashboard/metrics.py.

The table gains a Borough column (approved by Darcelle Lee during #23), so the
two neighborhoods named Sunnyside can be told apart. For a neighborhood with
10 or more deals but too few priced ones, these tests check the price change
and the missing label only; the deal change cell is the subject of #40.
"""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from test_momentum_screen import (
    APP, SCREEN, _bar_charts, _blanks_read_not_enough, _direction, _number, _on_screen,
    _same_pct, _tile,
)

COLUMNS = ["Neighborhood", "Borough", "Price change", "Deal change", "Direction"]
ALL_BOROUGHS = "All"
BOROUGHS = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]
ALL_TYPES = "All types"
TYPES = {
    "Walk-ups": (7, 14),
    "Elevator buildings": (8,),
    "Offices": (18,),
    "Warehouses": (25,),
    "Vacant land": (5, 26),
}


def _label(price, deals):
    """The Direction label, worked out here from the two changes."""
    if price == 0 or deals == 0:
        return None
    if price > 0:
        return "heating" if deals > 0 else "price up on falling deals"
    return "deals up on falling price" if deals > 0 else "cooling"


def _independent(engine, borough: str, type_name: str) -> dict:
    """Each neighborhood's Jan-Sep 2025 and 2026 figures for one choice of
    filters, keyed by (upper-case neighborhood, borough)."""
    if type_name == ALL_TYPES:
        deal_ids, price_ids = "5, 7, 8, 14, 18, 25, 26", "7, 8, 14, 18, 25"
    else:
        deal_ids = price_ids = ", ".join(str(i) for i in TYPES[type_name])
    where = "" if borough == ALL_BOROUGHS else "AND b.borough_name = :borough"
    rows = metrics.read_sql(engine, f"""
        WITH numbered AS (
            SELECT sale_date, sale_price, borough_id, neighborhood_id, category_id,
                   ROW_NUMBER() OVER (p ORDER BY sale_id) AS n,
                   SUM(gross_sq_ft) OVER p AS floor_area,
                   MIN(COALESCE(gross_sq_ft, 0)) OVER p AS smallest_floor,
                   SUM(land_sq_ft) OVER p AS lot_area,
                   MIN(COALESCE(land_sq_ft, 0)) OVER p AS smallest_lot
            FROM sale
            WHERE sale_price >= 10000
              AND category_id IN (5, 7, 8, 14, 18, 25, 26)
              AND address NOT LIKE '%,%'
            WINDOW p AS (PARTITION BY sale_date, sale_price, borough_id)
        ),
        first_rows AS (
            SELECT borough_id, neighborhood_id, category_id,
                   EXTRACT(YEAR FROM sale_date)::int AS year,
                   CASE
                       WHEN category_id IN (5, 26) THEN
                           CASE WHEN smallest_lot > 0 THEN sale_price / lot_area END
                       WHEN smallest_floor > 0 THEN sale_price / floor_area
                   END AS price
            FROM numbered
            WHERE n = 1 AND EXTRACT(MONTH FROM sale_date) <= 9
              AND EXTRACT(YEAR FROM sale_date) IN (2025, 2026)
              AND category_id IN ({deal_ids})
        )
        SELECT h.neighborhood_name, b.borough_name, f.year, COUNT(*) AS deals,
               COUNT(f.price) FILTER (WHERE f.category_id IN ({price_ids})) AS priced,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.price)
                   FILTER (WHERE f.category_id IN ({price_ids})) AS median
        FROM first_rows f
        JOIN neighborhood h ON h.neighborhood_id = f.neighborhood_id
        JOIN borough b ON b.borough_id = f.borough_id
        WHERE TRUE {where}
        GROUP BY h.neighborhood_id, h.neighborhood_name, b.borough_name, f.year
        """, None if borough == ALL_BOROUGHS else {"borough": borough})

    years = {}
    for r in rows.itertuples():
        key = (r.neighborhood_name.upper(), r.borough_name)
        years.setdefault(key, {})[int(r.year)] = (int(r.deals), int(r.priced), r.median)
    out = {}
    for key, found in years.items():
        (d_then, p_then, m_then), (d_now, p_now, m_now) = (
            found.get(y, (0, 0, None)) for y in (2025, 2026)
        )
        qualifies = min(d_then, d_now, p_then, p_now) >= 10
        price = (float(m_now) - float(m_then)) / float(m_then) * 100 if qualifies else None
        deals = (d_now - d_then) / d_then * 100 if qualifies else None
        out[key] = {
            "deals": (d_then, d_now),
            "priced": (p_then, p_now),
            "qualifies": qualifies,
            "price": price,
            "deal": deals,
            "label": _label(price, deals) if qualifies else None,
        }
    return out


@pytest.fixture(scope="module")
def screens(engine):
    """The momentum screen for a chosen borough and property type, opened once each."""
    opened = {}

    def open_with(borough: str, type_name: str) -> AppTest:
        if (borough, type_name) not in opened:
            app = AppTest.from_file(str(APP), default_timeout=90).run()
            for radio in app.sidebar.radio:
                match = [o for o in radio.options if SCREEN in o]
                if match:
                    app = radio.set_value(match[0]).run()
                    break
            _on_screen(app)
            for label, options, choice in (
                ("Borough", [ALL_BOROUGHS, *BOROUGHS], borough),
                ("Property type", [ALL_TYPES, *TYPES], type_name),
            ):
                boxes = [b for b in app.sidebar.selectbox if b.label == label]
                assert len(boxes) == 1, f"No '{label}' dropdown in the sidebar"
                assert list(boxes[0].options) == options, boxes[0].options
                if boxes[0].value != choice:
                    assert boxes[0].value == options[0], f"{label} should start on {options[0]}"
                    app = boxes[0].set_value(choice).run()
            assert not app.exception, [e.message for e in app.exception]
            opened[(borough, type_name)] = app
        return opened[(borough, type_name)]

    return open_with


def _rows(app) -> dict:
    """The neighborhood table, keyed by (upper-case neighborhood, borough)."""
    for element in app.dataframe:
        table = element.value
        if "Neighborhood" in table.columns and "Direction" in table.columns:
            assert list(table.columns) == COLUMNS, f"Table columns are {list(table.columns)}"
            return {(r["Neighborhood"].upper(), r["Borough"]): r for _, r in table.iterrows()}
    pytest.fail("No neighborhood table on the screen")


def _check_too_few(rows: dict, expected: dict) -> None:
    """AC-4: every group short of either 10-deal minimum has an empty price
    change (shown as "Not enough deals") and no direction label. Cells changed
    from text to empty during #42 with Darcelle Lee's approval."""
    for key, figures in expected.items():
        if figures["qualifies"]:
            continue
        row = rows[key]
        assert pd.isna(row["Price change"]), key
        assert _direction(row["Direction"]) is None, key
        if min(figures["deals"]) < 10:
            assert pd.isna(row["Deal change"]), key


def test_ac4_momentum_filter(engine, screens):
    """AC-4: the 10-deal minimum still holds once the reader filters. Sunnyside
    (Queens) has 10 deals in both years but 9 priced in 2025; Brooklyn walk-ups
    has neighborhoods with under 10 deals; Staten Island has none that qualify."""
    queens = _independent(engine, "Queens", ALL_TYPES)
    sunnyside = ("SUNNYSIDE", "Queens")
    assert queens[sunnyside]["deals"] == (10, 10)
    assert queens[sunnyside]["priced"] == (9, 10)
    app = screens("Queens", ALL_TYPES)
    rows = _rows(app)
    assert {borough for _, borough in rows} == {"Queens"}
    _check_too_few(rows, queens)
    _blanks_read_not_enough(app)
    assert all("SUNNYSIDE" not in chart for chart in _bar_charts(app))

    walkups = _independent(engine, "Brooklyn", "Walk-ups")
    assert any(min(f["deals"]) < 10 for f in walkups.values())
    _check_too_few(_rows(screens("Brooklyn", "Walk-ups")), walkups)

    staten = _independent(engine, "Staten Island", ALL_TYPES)
    assert not any(f["qualifies"] for f in staten.values())
    app = screens("Staten Island", ALL_TYPES)
    _check_too_few(_rows(app), staten)
    assert _bar_charts(app) == []
    for words in ("Heating", "Cooling", "enough deals"):
        assert _tile(app, words) == 0
    notes = " ".join(str(b.value) for b in [*app.info, *app.markdown, *app.caption])
    assert "heating neighborhoods" in notes and "cooling neighborhoods" in notes


@pytest.mark.parametrize("borough, type_name", [
    ("Brooklyn", "Walk-ups"),
    ("Queens", ALL_TYPES),
    (ALL_BOROUGHS, "Vacant land"),
])
def test_ac4_momentum_filter_reconciles(engine, screens, borough, type_name):
    """With filters chosen, every figure on the screen follows them: the three
    tiles, both bar charts and every table row match the database."""
    expected = _independent(engine, borough, type_name)
    app = screens(borough, type_name)

    qualifying = {k: f for k, f in expected.items() if f["qualifies"]}
    heating = {k: f for k, f in qualifying.items() if f["label"] == "heating"}
    cooling = {k: f for k, f in qualifying.items() if f["label"] == "cooling"}
    assert _tile(app, "Heating") == len(heating)
    assert _tile(app, "Cooling") == len(cooling)
    assert _tile(app, "enough deals") == len(qualifying)

    top = sorted(heating, key=lambda k: heating[k]["price"], reverse=True)[:10]
    wanted = [keys for keys in (top, list(cooling)) if keys]
    shown = _bar_charts(app)
    assert len(shown) == len(wanted)
    for chart, keys in zip(shown, wanted):
        assert sorted(chart) == sorted(name for name, _ in keys)
        for key in keys:
            assert _same_pct(chart[key[0]], qualifying[key]["price"]), key

    rows = _rows(app)
    assert sorted(rows) == sorted(expected)
    for key, figures in qualifying.items():
        row = rows[key]
        assert _number(row["Price change"]) == round(figures["price"], 1), key
        assert _number(row["Deal change"]) == round(figures["deal"], 1), key
        assert _direction(row["Direction"]) == figures["label"], key
    _check_too_few(rows, expected)
