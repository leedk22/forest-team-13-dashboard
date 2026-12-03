"""Issue #15: neighborhood change and direction labels (AC-11 to AC-14).

Each test compares neighborhood_change with an independent calculation: deals
rebuilt row by row from the raw `sale` table with window functions (not the
GROUP BY in dashboard/metrics.py), and medians, changes and labels worked out
in pandas, so a wrong rule cannot agree with itself.
"""

import math

import pandas as pd

from dashboard import metrics

REAL_SALE = (
    "sale_price >= 10000 AND category_id IN (5, 7, 8, 14, 18, 25, 26) "
    "AND address NOT LIKE '%,%'"
)
BUILDINGS = {7, 8, 14, 18, 25}
LAND = {5, 26}

HEATING = "heating"
COOLING = "cooling"
DEALS_UP = "deals up on falling price"
PRICE_UP = "price up on falling deals"


def _independent_deals(engine) -> pd.DataFrame:
    """One row per deal, Jan-Sep 2025 and 2026, with its neighborhood.

    A deal takes the neighborhood and property type of its first property
    (lowest sale_id). If any property in it has its area missing or 0, the
    deal has no price per square foot.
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
    return out[(dates.dt.month <= 9) & out["year"].isin([2025, 2026])]


def _independent_table(engine) -> pd.DataFrame:
    """Every neighborhood's 2025 and 2026 figures and its label, in pandas.

    All property types: deals count all five, the median uses buildings only.
    """
    deals = _independent_deals(engine)
    names = metrics.read_sql(engine, "SELECT neighborhood_id, neighborhood_name FROM neighborhood")
    rows = []
    for nid, d in deals.groupby("neighborhood_id"):
        row = {"neighborhood_id": nid}
        for year in (2025, 2026):
            y = d[d["year"] == year]
            prices = y.loc[y["deal_category"].isin(BUILDINGS), "price_per_sq_ft"].dropna()
            row[f"deals_{year}"] = len(y)
            row[f"priced_{year}"] = len(prices)
            row[f"median_{year}"] = prices.median() if len(prices) else math.nan
        qualifies = min(row["deals_2025"], row["deals_2026"], row["priced_2025"], row["priced_2026"]) >= 10
        row["qualifies"] = qualifies
        # AC-4 (changed during #40, approved by Levi Whitener): the deal change
        # needs 10 deals in each year; the price change and label also need 10
        # priced deals in each year.
        if min(row["deals_2025"], row["deals_2026"]) >= 10:
            row["deals_change_pct"] = (row["deals_2026"] - row["deals_2025"]) / row["deals_2025"] * 100
        else:
            row["deals_change_pct"] = math.nan
        if qualifies:
            row["price_change_pct"] = (row["median_2026"] - row["median_2025"]) / row["median_2025"] * 100
            dp, pp = row["deals_change_pct"], row["price_change_pct"]
            if dp == 0 or pp == 0:
                row["label"] = None
            elif pp > 0 and dp > 0:
                row["label"] = HEATING
            elif pp < 0 and dp < 0:
                row["label"] = COOLING
            elif pp > 0:
                row["label"] = PRICE_UP
            else:
                row["label"] = DEALS_UP
        else:
            row["price_change_pct"] = math.nan
            row["label"] = None
        rows.append(row)
    return pd.DataFrame(rows).merge(names, on="neighborhood_id")


def _same(a, b) -> bool:
    """Equal to the cent, or both empty."""
    a, b = float(a), float(b)
    return (math.isnan(a) and math.isnan(b)) or abs(a - b) < 0.01


def _label(value):
    """A missing label, however pandas stores it, reads as None."""
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else value


def _check_all(found: pd.DataFrame, independent: pd.DataFrame) -> None:
    """Every neighborhood agrees with the independent table on every column."""
    assert sorted(found["neighborhood_id"]) == sorted(independent["neighborhood_id"])
    ind = independent.set_index("neighborhood_id")
    for _, row in found.iterrows():
        exp = ind.loc[row["neighborhood_id"]]
        assert row["neighborhood_name"] == exp["neighborhood_name"]
        for col in ("deals_2025", "deals_2026", "priced_2025", "priced_2026"):
            assert int(row[col]) == int(exp[col]), (row["neighborhood_name"], col)
        for col in ("median_2025", "median_2026", "deals_change_pct", "price_change_pct"):
            assert _same(row[col], exp[col]), (row["neighborhood_name"], col)
        assert _label(row["label"]) == _label(exp["label"]), row["neighborhood_name"]


def _one(found: pd.DataFrame, name: str) -> pd.Series:
    row = found[found["neighborhood_name"].str.upper() == name.upper()]
    assert len(row) == 1, name
    return row.iloc[0]


def test_ac11_upper_west_side_reconciles(engine):
    """AC-11: Upper West Side (59-79), 2025 to 2026: median price per square foot
    $566.56 to $930.17 (+64.2%), deals 10 to 17 (+70.0%)."""
    found = metrics.neighborhood_change(engine)
    _check_all(found, _independent_table(engine))

    uws = _one(found, "Upper West Side (59-79)")
    assert round(float(uws["median_2025"]), 2) == 566.56
    assert round(float(uws["median_2026"]), 2) == 930.17
    assert round(float(uws["price_change_pct"]), 1) == 64.2
    assert (int(uws["deals_2025"]), int(uws["deals_2026"])) == (10, 17)
    assert round(float(uws["deals_change_pct"]), 1) == 70.0


def test_ac12_label_counts_reconcile(engine):
    """AC-12: 40 neighborhoods qualify: 18 heating, 6 cooling, 8 deals up on
    falling price, 6 price up on falling deals, 2 with no label (Midtown West
    and Morrisania/Longwood, where deals are flat)."""
    found = metrics.neighborhood_change(engine)
    _check_all(found, _independent_table(engine))

    qualifying = found[found["qualifies"].astype(bool)]
    assert len(qualifying) == 40
    labels = qualifying["label"].map(_label)
    assert (labels == HEATING).sum() == 18
    assert (labels == COOLING).sum() == 6
    assert (labels == DEALS_UP).sum() == 8
    assert (labels == PRICE_UP).sum() == 6
    no_label = qualifying[labels.isna()]
    assert sorted(no_label["neighborhood_name"].str.upper()) == sorted(
        ["MIDTOWN WEST", "MORRISANIA/LONGWOOD"]
    )
    assert (no_label["deals_2025"] == no_label["deals_2026"]).all()
    # A neighborhood that does not qualify never carries a label.
    assert found.loc[~found["qualifies"].astype(bool), "label"].map(_label).isna().all()


def test_ac13_price_up_deals_down_reconciles(engine):
    """AC-13: of the 40, "price up on falling deals" lists Ridgewood, Astoria, Greenpoint,
    Sunset Park, Bedford Stuyvesant and Mott Haven/Port Morris."""
    found = metrics.neighborhood_change(engine)
    _check_all(found, _independent_table(engine))

    price_up = found[found["label"].map(_label) == PRICE_UP]
    got = {
        r["neighborhood_name"].upper(): (round(float(r["price_change_pct"]), 1), round(float(r["deals_change_pct"]), 1))
        for _, r in price_up.iterrows()
    }
    assert got == {
        "RIDGEWOOD": (32.2, -7.5),
        "ASTORIA": (21.0, -22.2),
        "GREENPOINT": (20.9, -26.3),
        "SUNSET PARK": (12.5, -16.1),
        "BEDFORD STUYVESANT": (4.2, -14.3),
        "MOTT HAVEN/PORT MORRIS": (4.2, -23.5),
    }


def test_ac14_flat_no_label(engine):
    """AC-14: Midtown West has 13 deals in both years, so it shows no label."""
    found = metrics.neighborhood_change(engine)
    _check_all(found, _independent_table(engine))

    mw = _one(found, "Midtown West")
    assert (int(mw["deals_2025"]), int(mw["deals_2026"])) == (13, 13)
    assert bool(mw["qualifies"])
    assert float(mw["deals_change_pct"]) == 0
    assert _label(mw["label"]) is None
