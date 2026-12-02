"""Issue #13: price per square foot by year and borough (AC-5, AC-7, AC-8).

Each test compares the function the screens will call with an independent
calculation: per-deal figures built here with window functions instead of
GROUP BY, and medians taken in pandas instead of SQL, so a wrong rule cannot
agree with itself.
"""

import pandas as pd

from dashboard import metrics

REAL_SALE = (
    "sale_price >= 10000 AND category_id IN (5, 7, 8, 14, 18, 25, 26) "
    "AND address NOT LIKE '%,%'"
)
BUILDINGS = {7, 8, 14, 18, 25}
LAND = {5, 26}
BROOKLYN = 3


def _independent_deals(engine) -> pd.DataFrame:
    """One row per deal, built a different way from dashboard/metrics.py.

    A deal's property type is its first property's (lowest sale_id). Its area
    is floor area for buildings and lot area for vacant land; if any of its
    properties has that area missing or 0, the deal has no price per square foot.
    """
    rows = metrics.read_sql(
        engine,
        f"""SELECT sale_date, sale_price, borough_id,
                   FIRST_VALUE(category_id) OVER (
                       PARTITION BY sale_date, sale_price, borough_id
                       ORDER BY sale_id) AS deal_category,
                   gross_sq_ft, land_sq_ft
            FROM sale WHERE {REAL_SALE}""",
    )
    rows["sale_price"] = rows["sale_price"].astype(float)
    rows["area"] = rows["land_sq_ft"].where(
        rows["deal_category"].isin(LAND), rows["gross_sq_ft"]
    )
    keys = ["sale_date", "sale_price", "borough_id"]
    out = rows.groupby(keys).agg(
        deal_category=("deal_category", "first"),
        area_total=("area", "sum"),
        area_missing=("area", lambda a: bool(a.isna().any() or (a == 0).any())),
    ).reset_index()
    out["price_per_sq_ft"] = (out["sale_price"] / out["area_total"]).where(
        ~out["area_missing"]
    )
    out["year"] = pd.to_datetime(out["sale_date"]).dt.year
    out["jan_sep"] = pd.to_datetime(out["sale_date"]).dt.month <= 9
    return out


def _independent_yearly(deals: pd.DataFrame) -> pd.DataFrame:
    """Deals and building median price per square foot per year, Jan-Sep."""
    period = deals[deals["jan_sep"]]
    buildings = period[period["deal_category"].isin(BUILDINGS)]
    return pd.DataFrame({
        "deals": period.groupby("year").size(),
        "median_price_per_sq_ft": buildings.groupby("year")["price_per_sq_ft"].median(),
    })


def test_ac5_missing_area(engine):
    """AC-5: the 58 deals with an area of 0 or no area get no price per square foot
    but are still counted as deals."""
    found = metrics.deal_price_per_sq_ft(engine)
    independent = _independent_deals(engine)

    # Every deal is still there, priced or not.
    assert len(found) == len(independent) == 9732
    # The 58 deals with a missing area have no price per square foot.
    assert int(found["price_per_sq_ft"].isna().sum()) == int(independent["area_missing"].sum()) == 58
    # The yearly deal counts still include them.
    yearly = metrics.price_per_sq_ft_by_year(engine).set_index("year")
    assert {int(y): int(n) for y, n in yearly["deals"].items()} == {
        2023: 1832, 2024: 1855, 2025: 1979, 2026: 2131,
    }
    # Every priced deal matches the independent price (a part-missing deal is
    # never priced on the area of its other properties).
    keys = ["sale_date", "sale_price", "borough_id"]
    found_keyed = found.assign(
        sale_date=found["sale_date"].astype(str),
        sale_price=found["sale_price"].astype(float),
    )
    independent_keyed = independent.assign(sale_date=independent["sale_date"].astype(str))
    merged = found_keyed.merge(independent_keyed, on=keys, suffixes=("", "_independent"))
    assert len(merged) == 9732
    a = merged["price_per_sq_ft"].astype(float)
    b = merged["price_per_sq_ft_independent"]
    assert ((a.isna() & b.isna()) | ((a - b).abs() < 0.01)).all()


def test_ac7_yearly_figures_reconcile(engine):
    """AC-7: all property types, Jan-Sep: 1,832 / 1,855 / 1,979 / 2,131 deals and a
    building median of $373.33 / $367.06 / $364.27 / $380.00 per square foot."""
    found = metrics.price_per_sq_ft_by_year(engine).set_index("year")
    independent = _independent_yearly(_independent_deals(engine))

    found_deals = {int(y): int(n) for y, n in found["deals"].items()}
    found_median = {int(y): round(float(m), 2) for y, m in found["median_price_per_sq_ft"].items()}
    assert found_deals == {int(y): int(n) for y, n in independent["deals"].items()}
    assert found_median == {
        int(y): round(float(m), 2) for y, m in independent["median_price_per_sq_ft"].items()
    }
    assert found_deals == {2023: 1832, 2024: 1855, 2025: 1979, 2026: 2131}
    assert found_median == {2023: 373.33, 2024: 367.06, 2025: 364.27, 2026: 380.00}


def test_ac8_brooklyn_reconciles(engine):
    """AC-8: Brooklyn, 2023 to 2026: deals 707 to 823, building median $436 to $407."""
    found = metrics.price_per_sq_ft_by_year(engine, borough_id=BROOKLYN).set_index("year")
    deals = _independent_deals(engine)
    independent = _independent_yearly(deals[deals["borough_id"] == BROOKLYN])

    for year in (2023, 2026):
        assert int(found.loc[year, "deals"]) == int(independent.loc[year, "deals"])
        assert round(float(found.loc[year, "median_price_per_sq_ft"]), 2) == round(
            float(independent.loc[year, "median_price_per_sq_ft"]), 2
        )
    assert int(found.loc[2023, "deals"]) == 707
    assert int(found.loc[2026, "deals"]) == 823
    assert round(float(found.loc[2023, "median_price_per_sq_ft"])) == 436
    assert round(float(found.loc[2026, "median_price_per_sq_ft"])) == 407
