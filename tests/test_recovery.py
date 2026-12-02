"""Issue #14: change % and recovery verdict by borough (AC-4, AC-9, AC-21).

Each test compares borough_recovery with an independent calculation: deals
rebuilt row by row from the raw `sale` table (the helper from the #13 tests)
and medians and changes taken in pandas, so a wrong rule cannot agree with
itself.
"""

import math

import pandas as pd
from test_price_per_sq_ft import BUILDINGS, _independent_deals

from dashboard import metrics

WALKUPS = (7, 14)
NOT_ENOUGH = "not enough deals"
BOROUGHS = {1: "Manhattan", 2: "Bronx", 3: "Brooklyn", 4: "Queens", 5: "Staten Island"}


def _independent_row(deals: pd.DataFrame, borough_id: int, categories) -> dict:
    """One borough's 2023 and 2026 figures, Jan-Sep, worked out in pandas.

    With no property type chosen, deals count all five types and the median
    uses buildings only; with a type chosen, both use that type's deals.
    """
    d = deals[deals["jan_sep"] & (deals["borough_id"] == borough_id)]
    if categories is not None:
        d = d[d["deal_category"].isin(categories)]
        priced_pool = d
    else:
        priced_pool = d[d["deal_category"].isin(BUILDINGS)]
    row = {}
    for year in (2023, 2026):
        row[f"deals_{year}"] = int((d["year"] == year).sum())
        prices = priced_pool.loc[priced_pool["year"] == year, "price_per_sq_ft"].dropna()
        row[f"priced_{year}"] = int(len(prices))
        row[f"median_{year}"] = float(prices.median()) if len(prices) else math.nan
    enough_deals = row["deals_2023"] >= 10 and row["deals_2026"] >= 10
    enough_prices = row["priced_2023"] >= 10 and row["priced_2026"] >= 10
    row["deals_change_pct"] = (
        (row["deals_2026"] - row["deals_2023"]) / row["deals_2023"] * 100
        if enough_deals else math.nan
    )
    row["price_change_pct"] = (
        (row["median_2026"] - row["median_2023"]) / row["median_2023"] * 100
        if enough_deals and enough_prices else math.nan
    )
    if not (enough_deals and enough_prices):
        row["verdict"] = NOT_ENOUGH
    else:
        up = (row["deals_2026"] >= row["deals_2023"]) + (row["median_2026"] >= row["median_2023"])
        row["verdict"] = ["not recovered", "partly", "recovered"][up]
    return row


def _same(a, b) -> bool:
    """Equal to the cent, or both empty."""
    a, b = float(a), float(b)
    return (math.isnan(a) and math.isnan(b)) or abs(a - b) < 0.01


def _check_borough(found: pd.DataFrame, independent: dict, borough_id: int) -> None:
    row = found[found["borough_id"] == borough_id]
    assert len(row) == 1
    row = row.iloc[0]
    assert row["borough_name"] == BOROUGHS[borough_id]
    for year in (2023, 2026):
        assert int(row[f"deals_{year}"]) == independent[f"deals_{year}"]
        assert int(row[f"priced_{year}"]) == independent[f"priced_{year}"]
        assert _same(row[f"median_{year}"], independent[f"median_{year}"])
    assert _same(row["deals_change_pct"], independent["deals_change_pct"])
    assert _same(row["price_change_pct"], independent["price_change_pct"])
    assert row["verdict"] == independent["verdict"]


def test_ac4_not_enough_deals(engine):
    """AC-4: a group with fewer than 10 deals in either period (or fewer than 10
    with a price per square foot) reads "not enough deals" and shows no change."""
    deals = _independent_deals(engine)

    # Staten Island warehouses: 8 deals in 2023 and 2026 (7 priced in 2023).
    found = metrics.borough_recovery(engine, category_ids=(25,))
    independent = _independent_row(deals, 5, (25,))
    assert independent["deals_2023"] == 8 and independent["deals_2026"] == 8
    _check_borough(found, independent, 5)
    row = found[found["borough_id"] == 5].iloc[0]
    assert row["verdict"] == NOT_ENOUGH
    assert math.isnan(float(row["deals_change_pct"]))
    assert math.isnan(float(row["price_change_pct"]))

    # Staten Island offices: 13 and 11 deals, but only 10 priced in 2026, which is
    # enough, so the change shows and the verdict is a real one.
    found = metrics.borough_recovery(engine, category_ids=(18,))
    independent = _independent_row(deals, 5, (18,))
    assert (independent["priced_2023"], independent["priced_2026"]) == (13, 10)
    _check_borough(found, independent, 5)
    row = found[found["borough_id"] == 5].iloc[0]
    assert row["verdict"] != NOT_ENOUGH
    assert not math.isnan(float(row["price_change_pct"]))


def test_ac9_borough_verdicts_reconcile(engine):
    """AC-9: all property types: Manhattan and Queens "recovered"; the Bronx,
    Brooklyn and Staten Island "partly"; no borough "not recovered"."""
    found = metrics.borough_recovery(engine)
    deals = _independent_deals(engine)

    assert sorted(found["borough_id"]) == [1, 2, 3, 4, 5]
    for borough_id in BOROUGHS:
        _check_borough(found, _independent_row(deals, borough_id, None), borough_id)
    verdicts = found.set_index("borough_id")["verdict"].to_dict()
    assert verdicts == {
        1: "recovered", 2: "partly", 3: "partly", 4: "recovered", 5: "partly",
    }
    assert "not recovered" not in verdicts.values()


def test_ac21_walkup_verdict_reconciles(engine):
    """AC-21: Brooklyn walk-ups: deals 505 to 578, median price per square foot
    $430.56 to $407.42, verdict "partly"."""
    found = metrics.borough_recovery(engine, category_ids=WALKUPS)
    independent = _independent_row(_independent_deals(engine), 3, WALKUPS)
    _check_borough(found, independent, 3)

    row = found[found["borough_id"] == 3].iloc[0]
    assert (int(row["deals_2023"]), int(row["deals_2026"])) == (505, 578)
    assert round(float(row["median_2023"]), 2) == 430.56
    assert round(float(row["median_2026"]), 2) == 407.42
    assert row["verdict"] == "partly"
