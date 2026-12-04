"""Pull request #53 review: fixes made on the finished app before Demo Day."""

from pathlib import Path

from sqlalchemy.exc import OperationalError
from streamlit.testing.v1 import AppTest

from dashboard import metrics

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"


def _recovery(type_name: str = "All types") -> AppTest:
    app = AppTest.from_file(str(APP), default_timeout=90).run()
    app = app.sidebar.radio[0].set_value("Market recovery").run()
    if type_name != "All types":
        box = next(b for b in app.sidebar.selectbox if b.label == "Property type")
        app = box.set_value(type_name).run()
    assert not app.exception, [e.message for e in app.exception]
    return app


def test_price_tile_keeps_its_dollar_signs(engine):
    """Unescaped, the two dollar signs are read as markup and the tile garbles."""
    tile = next(m for m in _recovery().metric if m.label == "Price per sq ft vs 2023")
    assert tile.delta.count("\\$") == 2 and tile.delta.count("$") == 2, tile.delta


def test_vacant_land_is_labeled_per_lot_on_market_recovery(engine):
    app = _recovery("Vacant land")
    texts = [m.label for m in app.metric] + [h.value for h in app.subheader]
    texts += list(app.dataframe[0].value.columns)
    areas = [t.lower() for t in texts if "sq ft" in t.lower() or "square foot" in t.lower()]
    assert areas
    assert all("lot sq" in t for t in areas), areas


def test_ac23_database_failure_shows_a_short_note(monkeypatch):
    def unreachable(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("canceling statement due to timeout"))

    st_cache = __import__("streamlit").cache_data
    st_cache.clear()
    monkeypatch.setattr(metrics, "about", unreachable)  # the cover's one query
    monkeypatch.setattr("dashboard.db.get_engine", lambda: None)
    app = AppTest.from_file(str(APP), default_timeout=90).run()
    st_cache.clear()
    assert not app.exception, [e.message for e in app.exception]
    assert [e.value for e in app.error] == ["Couldn't load the data, please try again."]
