"""Issue #16: property type change, direction and deal shares (AC-15 to AC-17).

Each test compares the dashboard function with an independent calculation:
deals rebuilt row by row from the raw `sale` table with window functions (not
the GROUP BY in dashboard/metrics.py), and medians, changes, labels and
shares worked out in pandas, so a wrong rule cannot agree with itself.
"""

import math

import pandas as pd

from dashboard import metrics

REAL_SALE = (
    "sale_price >= 10000 AND category_id IN (5, 7, 8, 14, 18, 25, 26) "
    "AND address NOT LIKE '%,%'"
)
LAND = {5, 26}
TYPE_OF = {
    7: "Walk-ups", 14: "Walk-ups", 8: "Elevator buildings", 18: "Offices",
    25: "Warehouses", 5: "Vacant land", 26: "Vacant land",
}
TYPES = ["Walk-ups", "Elevator buildings", "Offices", "Warehouses", "Vacant land"]

HEATING = "heating"
COOLING = "cooling"
DEALS_UP = "deals up on falling price"
PRICE_UP = "price up on falling deals"


def _independent_deals(engine) -> pd.DataFrame:
    """One row per deal, Jan-Sep of every year, with its property type.

    A deal takes the property type of its first property (lowest sale_id). If
    any property in it has its area missing or 0, the deal has no price per
    square foot. Buildings use floor area, vacant land uses lot area.
    """
    rows = metrics.read_sql(
        engine,
        f"""SELECT sale_date, sale_price, borough_id,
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
        deal_category=("deal_category", "first"),
        area_total=("area", "sum"),
        area_missing=("area", lambda a: bool(a.isna().any() or (a == 0).any())),
    ).reset_index()
    out["price_per_sq_ft"] = (out["sale_price"] / out["area_total"]).where(
        ~out["area_missing"]
    )
    out["property_type"] = out["deal_category"].map(TYPE_OF)
    dates = pd.to_datetime(out["sale_date"])
    out["year"] = dates.dt.year
    return out[dates.dt.month <= 9]


def _independent_change(engine, borough_id: int | None = None) -> pd.DataFrame:
    """Each type's 2025 and 2026 figures and its label, in pandas.

    borough_id narrows to one borough (None for all).
    """
    deals = _independent_deals(engine)
    if borough_id is not None:
        deals = deals[deals["borough_id"] == borough_id]
    rows = []
    for name in TYPES:
        row = {"property_type": name}
        for year in (2025, 2026):
            y = deals[(deals["property_type"] == name) & (deals["year"] == year)]
            prices = y["price_per_sq_ft"].dropna()
            row[f"deals_{year}"] = len(y)
            row[f"priced_{year}"] = len(prices)
            row[f"median_{year}"] = prices.median() if len(prices) else math.nan
        row["qualifies"] = (
            min(row["deals_2025"], row["deals_2026"], row["priced_2025"], row["priced_2026"]) >= 10
        )
        # AC-4 (changed during #40, approved by Levi Whitener): the deal change
        # needs 10 deals in each year; the price change and label also need 10
        # priced deals in each year.
        dp = math.nan
        if min(row["deals_2025"], row["deals_2026"]) >= 10:
            dp = (row["deals_2026"] - row["deals_2025"]) / row["deals_2025"] * 100
        row["deals_change_pct"] = dp
        if row["qualifies"]:
            pp = (row["median_2026"] - row["median_2025"]) / row["median_2025"] * 100
            row["price_change_pct"] = pp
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
    return pd.DataFrame(rows)


def _independent_shares(engine, year: int) -> pd.DataFrame:
    """Each type's deal count and share of all deals in a year, in pandas."""
    deals = _independent_deals(engine)
    y = deals[deals["year"] == year]
    counts = y["property_type"].value_counts()
    out = pd.DataFrame({"property_type": TYPES})
    out["deals"] = out["property_type"].map(counts).fillna(0).astype(int)
    out["share_pct"] = out["deals"] / len(y) * 100
    return out


def _same(a, b) -> bool:
    """Equal to the cent, or both empty."""
    a, b = float(a), float(b)
    return (math.isnan(a) and math.isnan(b)) or abs(a - b) < 0.01


def _label(value):
    """A missing label, however pandas stores it, reads as None."""
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else value


def _check_change(found: pd.DataFrame, independent: pd.DataFrame) -> None:
    """Every type agrees with the independent table on every column."""
    assert list(found["property_type"]) == TYPES
    ind = independent.set_index("property_type")
    for _, row in found.iterrows():
        exp = ind.loc[row["property_type"]]
        for col in ("deals_2025", "deals_2026", "priced_2025", "priced_2026"):
            assert int(row[col]) == int(exp[col]), (row["property_type"], col)
        for col in ("median_2025", "median_2026", "deals_change_pct", "price_change_pct"):
            assert _same(row[col], exp[col]), (row["property_type"], col)
        assert bool(row["qualifies"]) == bool(exp["qualifies"]), row["property_type"]
        assert _label(row["label"]) == _label(exp["label"]), row["property_type"]


def _row(found: pd.DataFrame, name: str) -> pd.Series:
    rows = found[found["property_type"] == name]
    assert len(rows) == 1, name
    return rows.iloc[0]


def test_ac15_type_changes_reconcile(engine):
    """AC-15: all boroughs, Jan-Sep 2026 vs 2025: median price per square foot
    and deals for each of the five property types."""
    found = metrics.property_type_change(engine)
    _check_change(found, _independent_change(engine))

    expected = {  # type: (median 2025, median 2026, price %, deals 2025, deals 2026, deals %)
        "Walk-ups": (359.60, 375.12, 4.3, 1122, 1232, 9.8),
        "Elevator buildings": (152.78, 162.48, 6.3, 142, 190, 33.8),
        "Offices": (443.31, 496.09, 11.9, 165, 184, 11.5),
        "Warehouses": (443.83, 476.98, 7.5, 86, 132, 53.5),
        "Vacant land": (226.91, 255.88, 12.8, 464, 393, -15.3),
    }
    for name, (m25, m26, price_pct, d25, d26, deals_pct) in expected.items():
        r = _row(found, name)
        assert round(float(r["median_2025"]), 2) == m25, name
        assert round(float(r["median_2026"]), 2) == m26, name
        assert round(float(r["price_change_pct"]), 1) == price_pct, name
        assert (int(r["deals_2025"]), int(r["deals_2026"])) == (d25, d26), name
        assert round(float(r["deals_change_pct"]), 1) == deals_pct, name


def test_ac15_borough_filter_reconciles(engine):
    """AC-15 with the Borough filter: each borough's figures agree with the
    independent calculation for that borough alone, and the five boroughs'
    deals add up to the all-borough deals."""
    all_boroughs = metrics.property_type_change(engine)
    for borough_id in (1, 2, 3, 4, 5):
        found = metrics.property_type_change(engine, borough_id=borough_id)
        _check_change(found, _independent_change(engine, borough_id))
    brooklyn = metrics.property_type_change(engine, borough_id=3)
    assert int(brooklyn["deals_2026"].sum()) < int(all_boroughs["deals_2026"].sum())
    for year in (2025, 2026):
        total = sum(
            int(metrics.property_type_change(engine, borough_id=b)[f"deals_{year}"].sum())
            for b in (1, 2, 3, 4, 5)
        )
        assert total == int(all_boroughs[f"deals_{year}"].sum()), year


def test_ac16_type_labels(engine):
    """AC-16: walk-ups, elevator buildings, offices and warehouses read
    "heating"; vacant land reads "price up on falling deals"."""
    found = metrics.property_type_change(engine)
    _check_change(found, _independent_change(engine))

    for name in ("Walk-ups", "Elevator buildings", "Offices", "Warehouses"):
        assert _label(_row(found, name)["label"]) == HEATING, name
    assert _label(_row(found, "Vacant land")["label"]) == PRICE_UP


def test_ac17_shares_reconcile(engine):
    """AC-17: share of deals by type for Jan-Sep of 2023-2026, and each year's
    five shares add up to 100%."""
    expected = {  # type: shares for 2023 / 2024 / 2025 / 2026
        "Walk-ups": (59.5, 54.9, 56.7, 57.8),
        "Vacant land": (22.4, 25.8, 23.4, 18.4),
        "Elevator buildings": (5.0, 6.4, 7.2, 8.9),
    }
    for i, year in enumerate((2023, 2024, 2025, 2026)):
        found = metrics.property_type_shares(engine, year)
        independent = _independent_shares(engine, year)
        assert list(found["property_type"]) == TYPES, year
        for _, row in found.iterrows():
            exp = independent[independent["property_type"] == row["property_type"]].iloc[0]
            assert int(row["deals"]) == int(exp["deals"]), (year, row["property_type"])
            assert _same(row["share_pct"], exp["share_pct"]), (year, row["property_type"])
        assert round(float(found["share_pct"].sum()), 1) == 100.0, year
        assert int(found["deals"].sum()) == int(independent["deals"].sum()), year
        for name, shares in expected.items():
            got = float(found.loc[found["property_type"] == name, "share_pct"].iloc[0])
            assert round(got, 1) == shares[i], (year, name)


def test_ac17_share_change_reconciles(engine):
    """AC-17 / spec Change in share: 2026 compared with 2025, in percentage
    points (walk-ups: 57.8% minus 56.7% is +1.1 points)."""
    found = metrics.property_type_shares(engine, 2026, compare_year=2025)
    now = _independent_shares(engine, 2026).set_index("property_type")["share_pct"]
    before = _independent_shares(engine, 2025).set_index("property_type")["share_pct"]

    assert list(found["property_type"]) == TYPES
    for _, row in found.iterrows():
        name = row["property_type"]
        assert _same(row["share_pct"], now[name]), name
        assert _same(row["compare_share_pct"], before[name]), name
        assert _same(row["share_change_points"], now[name] - before[name]), name
    walk_ups = _row(found, "Walk-ups")
    assert round(float(walk_ups["share_change_points"]), 1) == 1.1
    # Shares of every year sum to 100%, so the changes cancel out.
    assert abs(float(found["share_change_points"].sum())) < 0.01
