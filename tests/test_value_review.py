"""Issue #44: Best value screen fixes from the #43 review (AC-4, AC-19, AC-20,
AC-22, and the vacant land labeling rule in spec.md).

Figures are checked against the independent deal rebuild from Issue #17, not
against dashboard/metrics.py.
"""

import pytest

from dashboard import metrics
from test_best_value import _neighborhood_id
from test_value_filter import BOROUGH_IDS, TYPES, _open, deals, names  # noqa: F401

ELEVATORS = (8,)
TYPES = {**TYPES, "Elevator buildings": ELEVATORS}
# (borough, property type) choices where exactly one neighborhood qualifies.
SINGLES = [
    ("Brooklyn", "Elevator buildings"),
    ("Brooklyn", "Vacant land"),
    ("Queens", "Warehouses"),
    ("Queens", "Vacant land"),
    ("Staten Island", "Vacant land"),
]


def _ranking(deals, names, borough: str, type_name: str):
    """Jan-Sep 2026: neighborhoods with at least 10 priced deals, most space first."""
    d = deals[(deals["year"] == 2026) & (deals["borough_id"] == BOROUGH_IDS[borough])
              & deals["deal_category"].isin(TYPES[type_name])]
    out = d.dropna(subset=["price_per_sq_ft"]).groupby("neighborhood_id")["price_per_sq_ft"].agg(
        ["size", "median"])
    out = out[out["size"] >= metrics.MIN_DEALS]
    out["space"] = 1_000_000 / out["median"]
    return out.sort_values("space", ascending=False).rename(index=names)


def _subheaders(app) -> list[str]:
    return [h.value.replace("\\", "") for h in app.subheader]


def _takeaway(app) -> str:
    """The screen's opening sentence: the markdown block starting '###'."""
    blocks = [m.value for m in app.markdown if m.value.startswith("### ")]
    assert blocks, "The screen opens with a takeaway"
    return blocks[0].removeprefix("### ").replace("\\", "")


def _captions(app) -> list[str]:
    return [c.value.replace("\\", "") for c in app.caption]


def _year_table(app):
    tables = [t.value for t in app.dataframe if "Year" in t.value.columns]
    assert tables, "A yearly table"
    return tables[0]


def _hovers(app) -> list[str]:
    import json
    return [t.get("hovertemplate", "") for e in app.get("plotly_chart")
            for t in json.loads(e.proto.spec)["data"]]


# ---- Fix 3: priced deals beside total deals -------------------------------

def test_ac19_gap_returns_borough_priced_deals(engine, deals):
    """The borough median rests on 576 priced Brooklyn walk-up deals of 578."""
    found = metrics.gap_vs_borough(engine, _neighborhood_id(engine, "CROWN HEIGHTS"),
                                   TYPES["Walk-ups"]).iloc[0]
    period = deals[(deals["year"] == 2026) & (deals["borough_id"] == 3)
                   & deals["deal_category"].isin(TYPES["Walk-ups"])]
    assert int(found["borough_deals"]) == len(period) == 578
    assert int(found["borough_priced_deals"]) == int(period["price_per_sq_ft"].count()) == 576


def test_ac22_year_table_has_priced_deals():
    """Crown Heights walk-ups: 'Priced deals' sits after 'Deals'; 2026 is 38 and 37."""
    app = _open("Brooklyn", "Walk-ups", "Crown Heights")
    table = _year_table(app)
    cols = list(table.columns)
    assert cols.index("Priced deals") == cols.index("Deals") + 1
    last = table[table["Year"] == 2026].iloc[0]
    assert (int(last["Deals"]), int(last["Priced deals"])) == (38, 37)


def test_ac19_borough_count_names_priced_deals():
    """'Brooklyn, 578 deals, 576 with a price per sq ft' on the tile and in the gap section."""
    app = _open("Brooklyn", "Walk-ups", "Crown Heights")
    wording = "578 deals, 576 with a price per sq ft"
    tiles = [m.delta for m in app.metric if m.label.startswith("Borough median")]
    assert tiles and wording in tiles[0]
    assert any(wording in c for c in _captions(app))


# ---- Fix 1: no rise or fall on thin years (AC-4, AC-22) -------------------

def test_ac22_thin_first_year_says_not_enough_deals(engine, deals):
    """Fordham walk-ups: 2023 has 3 priced deals, so no 'up from' or 'down from'."""
    hood_id = _neighborhood_id(engine, "FORDHAM")
    d = deals[(deals["neighborhood_id"] == hood_id) & deals["deal_category"].isin(TYPES["Walk-ups"])]
    by_year = d.groupby("year")["price_per_sq_ft"].agg(["count", "median"])
    assert by_year.loc[2023, "count"] < metrics.MIN_DEALS
    app = _open("Bronx", "Walk-ups", "Fordham")
    years = [h for h in _subheaders(app) if h.upper().startswith("FORDHAM:")]
    assert years, _subheaders(app)
    words = years[0].upper()
    assert f"${by_year.loc[2026, 'median']:,.0f} PER SQ FT IN 2026" in words
    assert "NOT ENOUGH DEALS" in words
    assert " UP " not in f" {words} " and " DOWN " not in f" {words} "
    # The line and table still show every year.
    assert [int(y) for y in _year_table(app)["Year"]] == [2023, 2024, 2025, 2026]


def test_ac22_enough_deals_still_states_direction():
    """Crown Heights walk-ups have 36 and 37 priced deals: the change still shows."""
    app = _open("Brooklyn", "Walk-ups", "Crown Heights")
    years = [h for h in _subheaders(app) if h.upper().startswith("CROWN HEIGHTS:")]
    assert years and "DOWN FROM $333 IN 2023" in years[0].upper(), _subheaders(app)


# ---- Fix 2: vacant land labeled per lot square foot -----------------------

def test_vacant_land_labels_say_lot_sq_ft():
    """With Vacant land chosen, every 'sq ft' on screen reads 'lot sq ft'."""
    app = _open("Queens", "Vacant land")
    texts = ([_takeaway(app)] + _subheaders(app)
             + [m.label for m in app.metric] + list(_year_table(app).columns)
             + _hovers(app))
    with_unit = [t for t in texts if "sq ft" in t.lower()]
    assert with_unit, texts
    bad = [t for t in with_unit if t.lower().count("sq ft") != t.lower().count("lot sq ft")]
    assert not bad, bad


def test_buildings_keep_plain_sq_ft():
    app = _open("Brooklyn", "Walk-ups", "Crown Heights")
    labels = [m.label for m in app.metric] + list(_year_table(app).columns)
    assert not [t for t in labels if "lot sq ft" in t.lower()]
    assert "Median $/sq ft" in labels


# ---- Fix 4: one qualifying neighborhood -----------------------------------

@pytest.mark.parametrize("borough, type_name", SINGLES)
def test_ac18_one_neighborhood_wording(deals, names, borough, type_name):
    """With one qualifying neighborhood the screen says it is the only one."""
    ranking = _ranking(deals, names, borough, type_name)
    assert len(ranking) == 1, "This choice should have exactly one qualifying neighborhood"
    hood = ranking.index[0]
    app = _open(borough, type_name)

    takeaway = _takeaway(app).upper()
    assert "BUYS THE MOST SPACE" not in takeaway
    assert f"{hood} IS THE ONLY NEIGHBORHOOD" in takeaway
    assert f"{ranking['space'].iloc[0]:,.0f}" in takeaway

    words = " ".join(_subheaders(app) + _captions(app)).upper()
    assert "ALL 1 NEIGHBORHOODS" not in words
    assert f"{hood} ONLY" not in words
    assert any(f"{hood} IS THE ONLY NEIGHBORHOOD" in h.upper() for h in _subheaders(app))


# ---- Fix 5: captions name the property type once --------------------------

@pytest.mark.parametrize("borough, type_name", [("Brooklyn", "Walk-ups"), ("Queens", "Vacant land")])
def test_captions_name_the_type_once(borough, type_name):
    app = _open(borough, type_name)
    marker = f"{type_name.lower()} only"
    repeated = [c for c in _captions(app) if c.lower().count(marker) > 1]
    assert not repeated, repeated
    ranking_caption = [c for c in _captions(app) if c.startswith(("Square feet", "Lot square feet"))]
    assert ranking_caption and borough in ranking_caption[0]
