"""Issue #18: the Market recovery screen (AC-6, AC-7, AC-8, AC-9).

Each test opens the app as a viewer would and reads what is on the screen:
the note, the number tiles, the verdict tiles, the two line charts and the
borough table. Every figure is compared with an independent SQL query that
builds deals with window functions instead of the GROUP BY in
dashboard/metrics.py.
"""

import base64
import json
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"
YEARS = (2023, 2024, 2025, 2026)
BOROUGHS = ("Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island")
VERDICTS = {
    "Manhattan": "recovered", "Queens": "recovered", "Bronx": "partly",
    "Brooklyn": "partly", "Staten Island": "partly",
}
TABLE_COLUMNS = [
    "Borough", "Deals 2023", "Deals 2026", "Deal change",
    "$/sq ft 2023", "$/sq ft 2026", "Price change", "Verdict",
]

# One row per deal: the first property (lowest sale_id) of each same-date,
# same-price, same-borough group. A building deal with any floor area missing
# or 0 has no price per square foot.
_DEALS = """
    WITH numbered AS (
        SELECT sale_date, sale_price, borough_id, category_id,
               ROW_NUMBER() OVER (
                   PARTITION BY sale_date, sale_price, borough_id
                   ORDER BY sale_id) AS n,
               SUM(gross_sq_ft) OVER (
                   PARTITION BY sale_date, sale_price, borough_id) AS area,
               MIN(COALESCE(gross_sq_ft, 0)) OVER (
                   PARTITION BY sale_date, sale_price, borough_id) AS smallest_area
        FROM sale
        WHERE sale_price >= 10000
          AND category_id IN (5, 7, 8, 14, 18, 25, 26)
          AND address NOT LIKE '%,%'
    ),
    first_rows AS (
        SELECT borough_id,
               EXTRACT(YEAR FROM sale_date)::int AS year,
               CASE WHEN category_id IN (7, 8, 14, 18, 25) AND smallest_area > 0
                    THEN sale_price / area END AS building_price
        FROM numbered
        WHERE n = 1 AND EXTRACT(MONTH FROM sale_date) <= 9
    )
"""
BY_YEAR_SQL = _DEALS + """
    SELECT year, COUNT(*) AS deals,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY building_price) AS median
    FROM first_rows
    GROUP BY year
    ORDER BY year
"""
BY_BOROUGH_SQL = _DEALS + """
    SELECT b.borough_name, f.year, COUNT(*) AS deals,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.building_price) AS median
    FROM first_rows f
    JOIN borough b ON b.borough_id = f.borough_id
    WHERE f.year IN (2023, 2026)
    GROUP BY b.borough_name, f.year
"""


def _independent_years(engine) -> dict:
    rows = metrics.read_sql(engine, BY_YEAR_SQL)
    return {int(r.year): (int(r.deals), float(r.median)) for r in rows.itertuples()}


def _independent_boroughs(engine) -> dict:
    rows = metrics.read_sql(engine, BY_BOROUGH_SQL)
    found = {}
    for r in rows.itertuples():
        found.setdefault(r.borough_name, {})[int(r.year)] = (int(r.deals), float(r.median))
    out = {}
    for name, years in found.items():
        (deals_then, price_then), (deals_now, price_now) = years[2023], years[2026]
        up = int(deals_now >= deals_then) + int(price_now >= price_then)
        out[name] = {
            "Deals 2023": deals_then,
            "Deals 2026": deals_now,
            "Deal change": (deals_now - deals_then) / deals_then * 100,
            "$/sq ft 2023": price_then,
            "$/sq ft 2026": price_now,
            "Price change": (price_now - price_then) / price_then * 100,
            "Verdict": ("not recovered", "partly", "recovered")[up],
        }
    return out


@pytest.fixture(scope="module")
def screen(engine):
    """The Market recovery screen, all property types, as it loads."""
    app = AppTest.from_file(str(APP), default_timeout=90).run()
    # If the app opens somewhere else, pick the screen in the sidebar.
    for radio in app.sidebar.radio:
        match = [o for o in radio.options if "Market recovery" in o]
        if match:
            app = radio.set_value(match[0]).run()
            break
    assert not app.exception, [e.message for e in app.exception]
    return app


def _words(app) -> str:
    """All the plain text on the screen, without Markdown marks."""
    blocks = [*app.markdown, *app.caption, *app.info]
    return " ".join(b.value for b in blocks).replace("\\", "").replace("*", "")


def _number(cell) -> float:
    """The number in a table cell or tile: "$436", "+16.3%", 707."""
    return float(str(cell).replace("$", "").replace(",", "").replace("%", "").replace("+", ""))


def _values(series) -> list:
    """A chart's values, whether Plotly sent them as a list or packed."""
    if isinstance(series, dict):
        raw = base64.b64decode(series["bdata"])
        return np.frombuffer(raw, dtype=series["dtype"]).tolist()
    return list(series)


def _lines(app) -> list[dict]:
    """Each line chart on the screen as {year: value}."""
    lines = []
    for element in app.get("plotly_chart"):
        for trace in json.loads(element.proto.spec)["data"]:
            if trace.get("type", "scatter") != "scatter":
                continue
            years = [int(float(x)) for x in _values(trace["x"])]
            lines.append(dict(zip(years, (float(y) for y in _values(trace["y"])))))
    return lines


def _borough_table(app):
    for element in app.dataframe:
        table = element.value
        if "Borough" in table.columns and "Verdict" in table.columns:
            assert list(table.columns) == TABLE_COLUMNS
            assert sorted(table["Borough"]) == sorted(BOROUGHS)
            return table.set_index("Borough")
    pytest.fail("No borough table (Borough ... Verdict) on the Market recovery screen")


def test_ac6_recovery_note(screen):
    """AC-6: the screen says how a real sale is counted and that the data
    cannot show rents or returns."""
    words = _words(screen)
    assert "How we count a real sale" in words
    assert "$10,000" in words
    assert "whole buildings and land" in words
    assert "one deal counted once" in words
    assert "cannot show rents or returns" in words


def test_ac7_recovery_screen(engine, screen):
    """AC-7: yearly deals 1,832 / 1,855 / 1,979 / 2,131 and building median
    price per square foot $373.33 / $367.06 / $364.27 / $380.00, on the line
    charts and the 2026 tiles."""
    independent = _independent_years(engine)
    deals = {year: independent[year][0] for year in YEARS}
    prices = {year: round(independent[year][1], 2) for year in YEARS}
    assert deals == {2023: 1832, 2024: 1855, 2025: 1979, 2026: 2131}
    assert prices == {2023: 373.33, 2024: 367.06, 2025: 364.27, 2026: 380.00}

    lines = [{y: round(v, 2) for y, v in line.items()} for line in _lines(screen)]
    assert deals in lines, "No line chart of deals by year"
    assert prices in lines, "No line chart of median price per square foot by year"

    tiles = [str(m.value) for m in screen.metric]
    assert f"{deals[2026]:,}" in tiles, "No 2026 deals tile"
    assert f"${independent[2026][1]:,.0f}" in tiles, "No 2026 price per square foot tile"
    shown = tiles + [str(m.delta) for m in screen.metric]
    for then, now in zip(independent[2023], independent[2026]):
        change = f"{abs(now - then) / then * 100:.1f}%"
        assert any(change in text for text in shown), f"No tile showing the {change} change vs 2023"


def test_ac8_recovery_screen(engine, screen):
    """AC-8: Brooklyn goes from 707 to 823 deals and from $436 to $407 per
    square foot; every borough's row matches the database."""
    independent = _independent_boroughs(engine)
    brooklyn = independent["Brooklyn"]
    assert (brooklyn["Deals 2023"], brooklyn["Deals 2026"]) == (707, 823)
    assert (round(brooklyn["$/sq ft 2023"]), round(brooklyn["$/sq ft 2026"])) == (436, 407)

    table = _borough_table(screen)
    for name in BOROUGHS:
        row, expected = table.loc[name], independent[name]
        for column in ("Deals 2023", "Deals 2026"):
            assert _number(row[column]) == expected[column], (name, column)
        for column in ("$/sq ft 2023", "$/sq ft 2026"):
            assert round(_number(row[column])) == round(expected[column]), (name, column)
        for column in ("Deal change", "Price change"):
            assert str(row[column]).endswith("%"), (name, column)
            assert _number(row[column]) == round(expected[column], 1), (name, column)


def test_ac9_recovery_screen(engine, screen):
    """AC-9: Manhattan and Queens read "recovered"; the Bronx, Brooklyn and
    Staten Island read "partly"; no borough reads "not recovered"."""
    independent = _independent_boroughs(engine)
    assert {n: r["Verdict"] for n, r in independent.items()} == VERDICTS

    tiles = {m.label: str(m.value).lower() for m in screen.metric if m.label in BOROUGHS}
    assert tiles == VERDICTS, "The five verdict tiles are missing or wrong"
    table = _borough_table(screen)
    assert {n: str(v).lower() for n, v in table["Verdict"].items()} == VERDICTS
