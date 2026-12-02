"""Issue #17: best value figures (AC-18, AC-19, AC-20).

Each test compares the figure with an independent calculation: deals rebuilt
row by row from the raw `sale` table with window functions (not the GROUP BY
in dashboard/metrics.py), and medians, rankings and gaps worked out in pandas,
so a wrong rule cannot agree with itself.
"""

import math

import pandas as pd

from dashboard import metrics

REAL_SALE = (
    "sale_price >= 10000 AND category_id IN (5, 7, 8, 14, 18, 25, 26) "
    "AND address NOT LIKE '%,%'"
)
LAND = {5, 26}
WALKUPS = (7, 14)
BROOKLYN = 3


def _independent_deals(engine) -> pd.DataFrame:
    """One row per deal, Jan-Sep of every year, with neighborhood and type.

    A deal takes the neighborhood and property type of its first property
    (lowest sale_id). If any property in it has its area missing or 0, the
    deal has no price per square foot. Land is priced per lot square foot.
    """
    rows = metrics.read_sql(
        engine,
        f"""SELECT sale_date, sale_price, borough_id,
                   FIRST_VALUE(neighborhood_id) OVER w AS neighborhood_id,
                   FIRST_VALUE(category_id) OVER w AS deal_category,
                   gross_sq_ft, land_sq_ft
            FROM sale WHERE {REAL_SALE}
            WINDOW w AS (PARTITION BY sale_date, sale_price, borough_id ORDER BY sale_id)""",
    )
    rows["sale_price"] = rows["sale_price"].astype(float)
    rows["area"] = rows["land_sq_ft"].where(
        rows["deal_category"].isin(LAND), rows["gross_sq_ft"]
    )
    keys = ["sale_date", "sale_price", "borough_id"]
    out = rows.groupby(keys).agg(
        neighborhood_id=("neighborhood_id", "first"),
        deal_category=("deal_category", "first"),
        area_total=("area", "sum"),
        area_missing=("area", lambda a: bool(a.isna().any() or (a == 0).any())),
    ).reset_index()
    out["price_per_sq_ft"] = (out["sale_price"] / out["area_total"]).where(
        ~out["area_missing"]
    )
    dates = pd.to_datetime(out["sale_date"])
    out["year"] = dates.dt.year
    return out[dates.dt.month <= 9]


def _neighborhood_id(engine, name: str) -> int:
    ids = metrics.read_sql(
        engine,
        "SELECT neighborhood_id FROM neighborhood WHERE UPPER(neighborhood_name) = :n",
        {"n": name.upper()},
    )
    assert len(ids) == 1, name
    return int(ids.iloc[0, 0])


def _same(a, b) -> bool:
    """Equal to the cent, or both empty."""
    a, b = float(a), float(b)
    return (math.isnan(a) and math.isnan(b)) or abs(a - b) < 0.01


def test_ac18_ranking_reconciles(engine):
    """AC-18: Brooklyn walk-ups, Jan-Sep 2026: 20 neighborhoods qualify (at least
    10 deals with a price per square foot); Crown Heights first at 4,034 sq ft
    per $1 million ($247.87), Carroll Gardens last at 804 ($1,243.37)."""
    found = metrics.best_value_ranking(engine, borough_id=BROOKLYN, category_ids=WALKUPS)

    deals = _independent_deals(engine)
    d = deals[
        (deals["year"] == 2026)
        & (deals["borough_id"] == BROOKLYN)
        & deals["deal_category"].isin(WALKUPS)
    ]
    priced = d.dropna(subset=["price_per_sq_ft"]).groupby("neighborhood_id")["price_per_sq_ft"]
    ind = pd.DataFrame({"priced_deals": priced.size(), "median": priced.median()})
    ind = ind[ind["priced_deals"] >= 10]
    ind["sq_ft_per_million"] = 1_000_000 / ind["median"]
    ind = ind.sort_values("sq_ft_per_million", ascending=False)

    assert len(found) == len(ind) == 20
    assert list(found["neighborhood_id"]) == list(ind.index)
    assert list(found["rank"]) == list(range(1, 21))
    for _, row in found.iterrows():
        exp = ind.loc[row["neighborhood_id"]]
        assert int(row["priced_deals"]) == int(exp["priced_deals"])
        assert _same(row["median_price_per_sq_ft"], exp["median"])
        assert _same(row["sq_ft_per_million"], exp["sq_ft_per_million"])

    first, last = found.iloc[0], found.iloc[-1]
    assert first["neighborhood_name"].upper() == "CROWN HEIGHTS"
    assert round(float(first["sq_ft_per_million"])) == 4034
    assert round(float(first["median_price_per_sq_ft"]), 2) == 247.87
    assert last["neighborhood_name"].upper() == "CARROLL GARDENS"
    assert round(float(last["sq_ft_per_million"])) == 804
    assert round(float(last["median_price_per_sq_ft"]), 2) == 1243.37


def test_ac19_gap_reconciles(engine):
    """AC-19: Crown Heights walk-ups against the Brooklyn walk-up median of
    $407.42 (578 deals): the gap is -39.2%."""
    crown_heights = _neighborhood_id(engine, "Crown Heights")
    found = metrics.gap_vs_borough(engine, neighborhood_id=crown_heights, category_ids=WALKUPS)
    assert len(found) == 1
    row = found.iloc[0]

    deals = _independent_deals(engine)
    walkups = deals[(deals["year"] == 2026) & deals["deal_category"].isin(WALKUPS)]
    borough = walkups[walkups["borough_id"] == BROOKLYN]
    hood = walkups[walkups["neighborhood_id"] == crown_heights]
    borough_median = borough["price_per_sq_ft"].median()
    hood_median = hood["price_per_sq_ft"].median()

    assert int(row["borough_id"]) == BROOKLYN
    assert int(row["borough_deals"]) == len(borough) == 578
    assert _same(row["borough_median"], borough_median)
    assert int(row["priced_deals"]) == int(hood["price_per_sq_ft"].notna().sum())
    assert _same(row["neighborhood_median"], hood_median)
    assert _same(row["gap_pct"], (hood_median - borough_median) / borough_median * 100)

    assert round(float(row["borough_median"]), 2) == 407.42
    assert round(float(row["neighborhood_median"]), 2) == 247.87
    assert round(float(row["gap_pct"]), 1) == -39.2


def test_ac20_yearly_price_reconciles(engine):
    """AC-20: Crown Heights walk-ups, median price per square foot $333.24 /
    $229.81 / $313.95 / $247.87 for 2023-2026, on 36 / 26 / 29 / 38 deals."""
    crown_heights = _neighborhood_id(engine, "Crown Heights")
    found = metrics.neighborhood_price_by_year(
        engine, neighborhood_id=crown_heights, category_ids=WALKUPS
    )

    deals = _independent_deals(engine)
    d = deals[(deals["neighborhood_id"] == crown_heights) & deals["deal_category"].isin(WALKUPS)]

    assert list(found["year"]) == [2023, 2024, 2025, 2026]
    for _, row in found.iterrows():
        y = d[d["year"] == row["year"]]
        assert int(row["deals"]) == len(y)
        assert int(row["priced_deals"]) == int(y["price_per_sq_ft"].notna().sum())
        assert _same(row["median_price_per_sq_ft"], y["price_per_sq_ft"].median())

    assert [round(float(v), 2) for v in found["median_price_per_sq_ft"]] == [
        333.24, 229.81, 313.95, 247.87,
    ]
    assert [int(v) for v in found["deals"]] == [36, 26, 29, 38]
