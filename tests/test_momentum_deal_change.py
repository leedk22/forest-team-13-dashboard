"""Issue #40: the Neighborhood momentum screen shows the deal change when only
the priced-deals rule fails (AC-4).

AC-4 says a change reads "not enough deals" when a group has fewer than 10
deals in either period, and that the 10-priced-deals rule applies when the
change is in price. So a neighborhood with 10 or more deals in both years but
fewer than 10 with a price per square foot has no price change and no
direction label, but it does have a deal change.

Figures come from the independent query in test_momentum_filter.py (deals
rebuilt with window functions, not the GROUP BY in dashboard/metrics.py).

During #42 the change cells became numbers, left empty (shown as "Not enough
deals") when there are too few deals. Changed with Darcelle Lee's approval.
"""

import math

import pandas as pd

from dashboard import metrics
from test_momentum_filter import ALL_TYPES, BOROUGHS, _independent, _rows, screens  # noqa: F401
from test_momentum_screen import _blanks_read_not_enough, _direction

# The Issue's list: with all property types, each borough viewed on its own.
PRICE_RULE_ONLY = {
    ("EAST VILLAGE", "Manhattan"),
    ("BAYCHESTER", "Bronx"),
    ("WAKEFIELD", "Bronx"),
    ("WILLIAMSBRIDGE", "Bronx"),
    ("FLATBUSH-EAST", "Brooklyn"),
    ("FORT GREENE", "Brooklyn"),
    ("GRAVESEND", "Brooklyn"),
    ("WILLIAMSBURG-SOUTH", "Brooklyn"),
    ("JAMAICA", "Queens"),
    ("MASPETH", "Queens"),
    ("SUNNYSIDE", "Queens"),
}


def _only_price_rule_fails(figures: dict) -> bool:
    return min(figures["deals"]) >= 10 and min(figures["priced"]) < 10


def _expected_deal_change(figures: dict) -> float:
    d_then, d_now = figures["deals"]
    return (d_now - d_then) / d_then * 100


def test_ac4_deal_change_shows_when_only_price_rule_fails(engine, screens):  # noqa: F811
    """AC-4: Sunnyside, Queens has 10 deals in 2025 and 10 in 2026 but only 9
    priced in 2025. Its Deal change reads 0.0%, its Price change reads "not
    enough deals", and it has no direction label."""
    queens = _independent(engine, "Queens", ALL_TYPES)
    sunnyside = ("SUNNYSIDE", "Queens")
    assert queens[sunnyside]["deals"] == (10, 10)
    assert queens[sunnyside]["priced"] == (9, 10)

    app = screens("Queens", ALL_TYPES)
    row = _rows(app)[sunnyside]
    assert row["Deal change"] == 0.0
    assert pd.isna(row["Price change"])
    assert _direction(row["Direction"]) is None
    _blanks_read_not_enough(app)


def test_ac4_deal_change_reconciles_for_every_priced_short_neighborhood(engine, screens):  # noqa: F811
    """AC-4: the 11 neighborhoods with enough deals but too few priced ones
    (East Village, Baychester, Wakefield, Williamsbridge, Flatbush-East, Fort
    Greene, Gravesend, Williamsburg-South, Jamaica, Maspeth, Sunnyside) each
    show the deal change the database gives, no price change and no label."""
    found = set()
    for borough in BOROUGHS:
        expected = _independent(engine, borough, ALL_TYPES)
        rows = _rows(screens(borough, ALL_TYPES))
        for key, figures in expected.items():
            if not _only_price_rule_fails(figures):
                continue
            found.add(key)
            row = rows[key]
            assert row["Deal change"] == round(_expected_deal_change(figures), 1), key
            assert pd.isna(row["Price change"]), key
            assert _direction(row["Direction"]) is None, key
    assert found == PRICE_RULE_ONLY


def test_ac4_deal_change_still_hidden_when_deals_are_short(engine, screens):  # noqa: F811
    """AC-4: a neighborhood with fewer than 10 deals in either year still reads
    "not enough deals" for both changes (the rule that must not change)."""
    short = 0
    for borough in BOROUGHS:
        expected = _independent(engine, borough, ALL_TYPES)
        rows = _rows(screens(borough, ALL_TYPES))
        for key, figures in expected.items():
            if min(figures["deals"]) >= 10:
                continue
            short += 1
            row = rows[key]
            assert pd.isna(row["Deal change"]), key
            assert pd.isna(row["Price change"]), key
            assert _direction(row["Direction"]) is None, key
    assert short > 0


def test_ac4_neighborhood_change_deal_change_without_price_change(engine):
    """AC-4, in the figures behind the screen: neighborhood_change gives a deal
    change, but no price change and no label, when only the priced rule fails."""
    for borough in BOROUGHS:
        expected = _independent(engine, borough, ALL_TYPES)
        found = metrics.neighborhood_change(engine, borough_id=_borough_id(engine, borough))
        for _, row in found.iterrows():
            key = (row["neighborhood_name"].upper(), borough)
            figures = expected[key]
            if not _only_price_rule_fails(figures):
                continue
            assert not row["qualifies"], key
            assert not math.isnan(row["deals_change_pct"]), key
            assert round(float(row["deals_change_pct"]), 1) == round(
                _expected_deal_change(figures), 1
            ), key
            assert math.isnan(row["price_change_pct"]), key
            assert pd.isna(row["label"]), key


def _borough_id(engine, name: str) -> int:
    return int(
        metrics.read_sql(
            engine,
            "SELECT borough_id FROM borough WHERE borough_name = :name",
            {"name": name},
        )["borough_id"].iloc[0]
    )
