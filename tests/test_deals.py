"""Issue #12: deal rules and yearly deal counts (AC-1, AC-2, AC-3, AC-10).

Each test compares the function the screens will call with a separate SQL
query written a different way, so a wrong rule cannot agree with itself.
"""

from conftest import scalar
from dashboard.metrics import deal_counts_by_year, deals, read_sql

REAL_SALE = "sale_price >= 10000 AND category_id IN (5, 7, 8, 14, 18, 25, 26)"


def test_ac1_deals_reconcile(engine):
    """AC-1: 10,969 real sales (no comma in the address) make 9,732 deals."""
    found = deals(engine)
    independent_deals = scalar(
        engine,
        f"""SELECT COUNT(*) FROM (
                SELECT 1 FROM sale
                WHERE {REAL_SALE} AND address NOT LIKE '%,%'
                GROUP BY sale_date, sale_price, borough_id) d""",
    )
    independent_rows = scalar(
        engine, f"SELECT COUNT(*) FROM sale WHERE {REAL_SALE} AND address NOT LIKE '%,%'"
    )
    assert len(found) == int(independent_deals) == 9732
    assert int(found["property_rows"].sum()) == int(independent_rows) == 10969
    assert (found["sale_price"] >= 10000).all()
    assert set(found["category_id"]) <= {5, 7, 8, 14, 18, 25, 26}


def test_ac2_two_buildings_one_deal(engine):
    """AC-2: the two Manhattan buildings sold on 17 Jun 2026 are one deal of 143,101 sq ft."""
    found = deals(engine)
    pair = found[
        (found["sale_date"].astype(str) == "2026-06-17")
        & (found["sale_price"].astype(float) == 75_000_000)
        & (found["borough_id"] == 1)
    ]
    independent_sq_ft = scalar(
        engine,
        """SELECT SUM(gross_sq_ft) FROM sale
           WHERE sale_date = '2026-06-17' AND sale_price = 75000000 AND borough_id = 1""",
    )
    assert len(pair) == 1
    assert int(pair.iloc[0]["property_rows"]) == 2
    assert int(pair.iloc[0]["gross_sq_ft"]) == int(independent_sq_ft) == 143101


def test_ac3_jan_sep_counts_reconcile(engine):
    """AC-3: every year covers 1 Jan to 30 Sep: 1,832 / 1,855 / 1,979 / 2,131 deals."""
    found = deal_counts_by_year(engine).set_index("year")["deals"]
    independent = read_sql(
        engine,
        f"""SELECT EXTRACT(YEAR FROM sale_date)::int AS year, COUNT(*) AS deals FROM (
                SELECT sale_date FROM sale
                WHERE {REAL_SALE} AND address NOT LIKE '%,%'
                  AND EXTRACT(MONTH FROM sale_date) <= 9
                GROUP BY sale_date, sale_price, borough_id) d
            GROUP BY 1 ORDER BY 1""",
    ).set_index("year")["deals"]
    assert {int(y): int(n) for y, n in found.items()} == {
        int(y): int(n) for y, n in independent.items()
    }
    assert {int(y): int(n) for y, n in found.items()} == {
        2023: 1832,
        2024: 1855,
        2025: 1979,
        2026: 2131,
    }


def test_ac10_no_unit_sales(engine):
    """AC-10: none of the 1,075 comma-address sales appears in any figure."""
    found = deals(engine)
    comma_rows = scalar(
        engine, f"SELECT COUNT(*) FROM sale WHERE {REAL_SALE} AND address LIKE '%,%'"
    )
    first_sales_with_comma = read_sql(
        engine,
        "SELECT COUNT(*) AS n FROM sale WHERE sale_id = ANY(:ids) AND address LIKE '%,%'",
        {"ids": [int(i) for i in found["first_sale_id"]]},
    ).iloc[0]["n"]
    assert int(comma_rows) == 1075
    assert int(first_sales_with_comma) == 0
    # Rows used + unit sales left out = every sale that passes the price and category tests.
    passing = scalar(engine, f"SELECT COUNT(*) FROM sale WHERE {REAL_SALE}")
    assert int(found["property_rows"].sum()) + int(comma_rows) == int(passing) == 12044
