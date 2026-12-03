"""Issue #22: the property type filter on the Market recovery screen (AC-4, AC-21).

Each test opens the app as a viewer would, picks a property type in the
sidebar, and reads the screen: number tiles, verdict tiles, the two line
charts and the borough table. Every figure is compared with an independent
SQL query that builds deals with window functions instead of the GROUP BY in
dashboard/metrics.py.
"""

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from test_recovery_screen import APP, BOROUGHS, YEARS, _borough_table, _lines, _number

FILTER_LABEL = "Property type"
ALL_TYPES = "All types"
TYPES = {
    "Walk-ups": (7, 14),
    "Elevator buildings": (8,),
    "Offices": (18,),
    "Warehouses": (25,),
    "Vacant land": (5, 26),
}
NOT_ENOUGH = "not enough deals"


def _deals_sql(type_name: str) -> str:
    """One row per deal of one property type, Jan-Sep: the first property
    (lowest sale_id) of each same-date, same-price, same-borough group. Land is
    priced per lot square foot, buildings per floor square foot; a deal with
    any of that area missing or 0 has no price per square foot."""
    ids = ", ".join(str(i) for i in TYPES[type_name])
    area = "land_sq_ft" if type_name == "Vacant land" else "gross_sq_ft"
    return f"""
    WITH numbered AS (
        SELECT sale_date, sale_price, borough_id, category_id,
               ROW_NUMBER() OVER g AS n,
               SUM({area}) OVER (PARTITION BY sale_date, sale_price, borough_id) AS area,
               MIN(COALESCE({area}, 0)) OVER (
                   PARTITION BY sale_date, sale_price, borough_id) AS smallest_area
        FROM sale
        WHERE sale_price >= 10000
          AND category_id IN (5, 7, 8, 14, 18, 25, 26)
          AND address NOT LIKE '%,%'
        WINDOW g AS (PARTITION BY sale_date, sale_price, borough_id ORDER BY sale_id)
    ),
    first_rows AS (
        SELECT borough_id,
               EXTRACT(YEAR FROM sale_date)::int AS year,
               CASE WHEN smallest_area > 0 THEN sale_price / area END AS price
        FROM numbered
        WHERE n = 1 AND EXTRACT(MONTH FROM sale_date) <= 9
          AND category_id IN ({ids})
    )
    """


def _independent_years(engine, type_name: str) -> dict:
    rows = metrics.read_sql(engine, _deals_sql(type_name) + """
        SELECT year, COUNT(*) AS deals,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price) AS median
        FROM first_rows GROUP BY year ORDER BY year""")
    return {int(r.year): (int(r.deals), float(r.median)) for r in rows.itertuples()}


def _independent_boroughs(engine, type_name: str) -> dict:
    rows = metrics.read_sql(engine, _deals_sql(type_name) + """
        SELECT b.borough_name, f.year, COUNT(*) AS deals, COUNT(f.price) AS priced,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.price) AS median
        FROM first_rows f JOIN borough b ON b.borough_id = f.borough_id
        WHERE f.year IN (2023, 2026)
        GROUP BY b.borough_name, f.year""")
    found = {}
    for r in rows.itertuples():
        found.setdefault(r.borough_name, {})[int(r.year)] = (int(r.deals), int(r.priced), float(r.median))
    out = {}
    for name in BOROUGHS:
        (d_then, p_then, m_then), (d_now, p_now, m_now) = (
            found.get(name, {}).get(y, (0, 0, float("nan"))) for y in (2023, 2026)
        )
        enough_deals = d_then >= 10 and d_now >= 10
        enough = enough_deals and p_then >= 10 and p_now >= 10
        up = int(d_now >= d_then) + int(m_now >= m_then)
        out[name] = {
            "Deals 2023": d_then,
            "Deals 2026": d_now,
            "$/sq ft 2023": m_then,
            "$/sq ft 2026": m_now,
            "Deal change": (d_now - d_then) / d_then * 100 if enough_deals else None,
            "Price change": (m_now - m_then) / m_then * 100 if enough else None,
            "Verdict": ("not recovered", "partly", "recovered")[up] if enough else NOT_ENOUGH,
        }
    return out


@pytest.fixture(scope="module")
def screens(engine):
    """The Market recovery screen for a chosen property type, opened once each."""
    opened = {}

    def open_with(type_name: str) -> AppTest:
        if type_name not in opened:
            app = AppTest.from_file(str(APP), default_timeout=90).run()
            for radio in app.sidebar.radio:
                match = [o for o in radio.options if "Market recovery" in o]
                if match:
                    app = radio.set_value(match[0]).run()
                    break
            boxes = [b for b in app.sidebar.selectbox if b.label == FILTER_LABEL]
            assert len(boxes) == 1, "No 'Property type' dropdown in the sidebar"
            box = boxes[0]
            assert list(box.options) == [ALL_TYPES, *TYPES], box.options
            assert box.value == ALL_TYPES, "The dropdown should start on All types"
            app = box.set_value(type_name).run()
            assert not app.exception, [e.message for e in app.exception]
            opened[type_name] = app
        return opened[type_name]

    return open_with


def _verdict_tiles(app) -> dict:
    return {m.label: str(m.value).lower() for m in app.metric if m.label in BOROUGHS}


def _check_table(app, independent: dict) -> None:
    table = _borough_table(app)
    for name in BOROUGHS:
        row, expected = table.loc[name], independent[name]
        for column in ("Deals 2023", "Deals 2026"):
            assert _number(row[column]) == expected[column], (name, column)
        for column in ("$/sq ft 2023", "$/sq ft 2026"):
            assert round(_number(row[column])) == round(expected[column]), (name, column)
        for column in ("Deal change", "Price change"):
            if expected[column] is None:
                assert str(row[column]) == NOT_ENOUGH, (name, column)
            else:
                assert _number(row[column]) == round(expected[column], 1), (name, column)
        assert str(row["Verdict"]).lower() == expected["Verdict"], name


def test_ac4_recovery_filter(engine, screens):
    """AC-4: with warehouses chosen, Staten Island has 8 deals in 2023 and 2026,
    so its changes read "not enough deals" and it gets no verdict."""
    app = screens("Warehouses")
    independent = _independent_boroughs(engine, "Warehouses")
    staten = independent["Staten Island"]
    assert (staten["Deals 2023"], staten["Deals 2026"]) == (8, 8)
    assert staten["Verdict"] == NOT_ENOUGH

    _check_table(app, independent)
    assert _verdict_tiles(app) == {n: r["Verdict"] for n, r in independent.items()}
    row = _borough_table(app).loc["Staten Island"]
    assert str(row["Deal change"]) == NOT_ENOUGH
    assert str(row["Price change"]) == NOT_ENOUGH


def test_ac21_recovery_filter(engine, screens):
    """AC-21: with walk-ups chosen, Brooklyn goes from 505 to 578 deals and from
    $430.56 to $407.42 per square foot, and its verdict reads "partly"."""
    app = screens("Walk-ups")
    brooklyn = _independent_boroughs(engine, "Walk-ups")["Brooklyn"]
    assert (brooklyn["Deals 2023"], brooklyn["Deals 2026"]) == (505, 578)
    assert round(brooklyn["$/sq ft 2023"], 2) == 430.56
    assert round(brooklyn["$/sq ft 2026"], 2) == 407.42

    row = _borough_table(app).loc["Brooklyn"]
    assert (_number(row["Deals 2023"]), _number(row["Deals 2026"])) == (505, 578)
    assert (round(_number(row["$/sq ft 2023"])), round(_number(row["$/sq ft 2026"]))) == (431, 407)
    assert str(row["Verdict"]).lower() == "partly"
    assert _verdict_tiles(app)["Brooklyn"] == "partly"


def test_ac21_recovery_filter_reconciles(engine, screens):
    """With walk-ups chosen, every figure on the screen follows the choice: the
    tiles, both line charts, the five verdict tiles and every table row match
    the database for walk-ups only."""
    app = screens("Walk-ups")
    years = _independent_years(engine, "Walk-ups")
    boroughs = _independent_boroughs(engine, "Walk-ups")

    lines = [{y: round(v, 2) for y, v in line.items()} for line in _lines(app)]
    assert {y: years[y][0] for y in YEARS} in lines, "Deals chart is not walk-ups only"
    assert {y: round(years[y][1], 2) for y in YEARS} in lines, "Price chart is not walk-ups only"

    tiles = [str(m.value) for m in app.metric]
    assert f"{years[2026][0]:,}" in tiles, "No walk-up 2026 deals tile"
    assert f"${years[2026][1]:,.0f}" in tiles, "No walk-up 2026 price per square foot tile"

    _check_table(app, boroughs)
    assert _verdict_tiles(app) == {n: r["Verdict"] for n, r in boroughs.items()}
