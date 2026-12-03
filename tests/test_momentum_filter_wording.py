"""Issue #23, review fixes: the sentences on the filtered Neighborhood momentum
screen (AC-4). Figures come from the independent query in
test_momentum_filter.py.
"""

import re

from test_momentum_filter import ALL_BOROUGHS, ALL_TYPES, _independent, screens  # noqa: F401
from test_momentum_screen import _words


def _sentences(app) -> str:
    """The plain text plus the section headlines."""
    headlines = " ".join(h.value for h in app.subheader).replace("\\", "")
    return f"{_words(app)} {headlines}"


def _many(count: int) -> str:
    return "neighborhood" if count == 1 else "neighborhoods"


def test_ac4_nothing_qualifies_wording(screens):  # noqa: F811
    """With no neighborhood to judge, the screen says so instead of counting zeros."""
    words = _sentences(screens("Staten Island", ALL_TYPES))
    assert "In Staten Island, no neighborhood has enough deals to compare" in words
    assert "No neighborhood has enough deals to compare" in words
    assert not re.search(r"0 neighborhoods", words)
    for misleading in ("top 0 of 0", "all 0", "No neighborhood is heating or cooling"):
        assert misleading not in words, misleading


def test_ac4_vacant_land_wording(engine, screens):  # noqa: F811
    """Vacant land is priced per lot square foot everywhere, and one is singular."""
    expected = _independent(engine, ALL_BOROUGHS, "Vacant land")
    assert sum(f["label"] == "price up on falling deals" for f in expected.values()) == 1
    words = _sentences(screens(ALL_BOROUGHS, "Vacant land"))
    assert "per lot square foot" in words
    assert "per square foot" not in words
    assert "1 neighborhood saw prices rise on falling deals" in words


def test_ac4_type_headline_wording(engine, screens):  # noqa: F811
    """The headlines name the property type and follow the filtered figures."""
    expected = _independent(engine, "Brooklyn", "Walk-ups")
    by_label = {}
    for key, figures in expected.items():
        by_label.setdefault(figures["label"], {})[key] = figures
    heating, cooling = by_label["heating"], by_label["cooling"]
    mixed = by_label.get("price up on falling deals", {})
    words = _sentences(screens("Brooklyn", "Walk-ups"))
    assert (f"For walk-ups in Brooklyn, {len(heating)} {_many(len(heating))} "
            f"{'is' if len(heating) == 1 else 'are'} heating, {len(cooling)} cooling") in words

    top = max(heating, key=lambda k: heating[k]["price"])
    bottom = min(cooling, key=lambda k: cooling[k]["price"])
    upper = words.upper()
    assert f"{top[0]} ROSE MOST, {heating[top]['price']:+.1f}%" in upper
    assert f"{bottom[0]} FELL MOST, {cooling[bottom]['price']:+.1f}%" in upper
    assert f"{len(mixed)} {_many(len(mixed))} saw prices rise on falling deals".upper() in upper
    if mixed:
        lead = max(mixed, key=lambda k: mixed[k]["price"])
        assert f"LED BY {lead[0]} ({mixed[lead]['price']:+.1f}% PRICE)" in upper


def test_ac4_bronx_wording(screens):  # noqa: F811
    words = _sentences(screens("Bronx", ALL_TYPES))
    assert "In the Bronx, " in words
    assert "the Bronx only" in words
    assert "In Bronx" not in words
