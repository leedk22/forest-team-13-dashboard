"""Issue #28, Make it yours: the cover page, the proof trail and the shortlist.

Every new number on screen is compared with an independent SQL query that
builds deals with DISTINCT ON and window functions, not the SQL in
dashboard/metrics.py.
"""

import html
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "streamlit_app.py"
SCREENS = ["Cover", "Proof trail", "Market recovery", "Neighborhood momentum",
           "Property mix", "Best value", "Shortlist"]
WHERE_TYPES = "category_id IN (5, 7, 8, 14, 18, 25, 26)"


def _open(screen: str | None = None) -> AppTest:
    app = AppTest.from_file(str(APP), default_timeout=90).run()
    if screen:
        app = app.sidebar.radio[0].set_value(screen).run()
    assert not app.exception, [e.message for e in app.exception]
    return app


def _trail(engine) -> list[int]:
    one = lambda sql: int(metrics.read_sql(engine, sql)["n"][0])
    passed = f"FROM sale WHERE sale_price >= 10000 AND {WHERE_TYPES} AND strpos(address, ',') = 0"
    return [
        one("SELECT COUNT(*) AS n FROM sale"),
        one("SELECT COUNT(*) - COUNT(*) FILTER (WHERE sale_price < 10000 OR sale_price IS NULL) "
            "AS n FROM sale"),
        one(f"SELECT COUNT(*) AS n FROM sale WHERE sale_price >= 10000 AND {WHERE_TYPES}"),
        one(f"SELECT COUNT(*) AS n {passed}"),
        one(f"SELECT COUNT(*) AS n FROM (SELECT DISTINCT sale_date, sale_price, borough_id "
            f"{passed}) AS d"),
    ]


def _verdicts(engine, min_price: int) -> dict:
    rows = metrics.read_sql(engine, f"""
        WITH numbered AS (
            SELECT sale_date, borough_id, category_id,
                   ROW_NUMBER() OVER w_ordered AS n,
                   sale_price / NULLIF(SUM(gross_sq_ft) OVER w, 0) AS price,
                   MIN(COALESCE(gross_sq_ft, 0)) OVER w AS smallest
            FROM sale
            WHERE sale_price >= {min_price} AND {WHERE_TYPES} AND strpos(address, ',') = 0
            WINDOW w AS (PARTITION BY sale_date, sale_price, borough_id),
                   w_ordered AS (PARTITION BY sale_date, sale_price, borough_id ORDER BY sale_id)
        )
        SELECT b.borough_name, EXTRACT(YEAR FROM sale_date)::int AS year, COUNT(*) AS deals,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price) FILTER (
                   WHERE category_id IN (7, 8, 14, 18, 25) AND smallest > 0) AS median
        FROM numbered JOIN borough b USING (borough_id)
        WHERE n = 1 AND EXTRACT(MONTH FROM sale_date) <= 9
          AND EXTRACT(YEAR FROM sale_date) IN (2023, 2026)
        GROUP BY 1, 2""")
    result = {}
    for name, group in rows.groupby("borough_name"):
        group = group.set_index("year")
        passed = int(group.deals[2026] >= group.deals[2023]) + int(
            group["median"][2026] >= group["median"][2023])
        result[name] = ["not recovered", "partly", "recovered"][passed]
    return result


def test_app_opens_on_the_cover_with_database_name_and_brief(engine):
    app = _open()
    assert list(app.sidebar.radio[0].options) == SCREENS
    assert app.sidebar.radio[0].value == "Cover"
    assert [t.value for t in app.title] == ["The Evidence Room"]
    name = metrics.read_sql(engine, "SELECT display_name FROM meta.about")["display_name"][0]
    assert any(name in m.value and "cornerstone" in m.value for m in app.markdown)
    brief = (ROOT / "briefs" / "stakeholder-email.md").read_text(encoding="utf-8").strip()
    shown = [html.unescape(h.proto.body) for h in app.get("html")]
    assert any(brief in body for body in shown), "brief is not on the cover word for word"
    assert any("rents or returns" in w.value for w in app.warning)


def test_proof_trail_counts_match_independent_sql(engine):
    expected = _trail(engine)
    row = metrics.proof_trail(engine).iloc[0]
    got = [int(row[c]) for c in
           ("all_rows", "priced_rows", "type_rows", "building_rows", "deals")]
    assert got == expected


def test_proof_trail_screen_shows_those_counts(engine):
    expected = _trail(engine)
    app = _open("Proof trail")
    tiles = {m.label: m.value for m in app.metric}
    assert tiles["Sale records"] == f"{expected[0]:,}"
    assert tiles["Real deals"] == f"{expected[4]:,}"
    assert tiles["Records removed or merged"] == f"{expected[0] - expected[4]:,}"
    steps = next(d.value for d in app.dataframe if "Step" in d.value.columns)
    assert list(steps["Records left"]) == [f"{n:,}" for n in expected]


@pytest.mark.parametrize("min_price", [100_000, 500_000])
def test_stricter_price_test_matches_independent_sql(engine, min_price):
    expected = _verdicts(engine, min_price)
    got = metrics.borough_recovery(engine, min_price=min_price)
    assert dict(zip(got.borough_name, got.verdict)) == expected


def test_challenge_headline_counts_the_verdicts_that_hold(engine):
    base, strict = _verdicts(engine, 10_000), _verdicts(engine, 100_000)
    held = sum(base[b] == strict[b] for b in base)
    app = _open("Proof trail")
    assert any(h.value.startswith(f"{held} of 5 borough verdicts hold")
               for h in app.subheader), [h.value for h in app.subheader]


def test_shortlist_cards_match_independent_sql(engine):
    rows = metrics.read_sql(engine, """
        WITH numbered AS (
            SELECT sale_date, neighborhood_id,
                   ROW_NUMBER() OVER w_ordered AS n,
                   sale_price / NULLIF(SUM(gross_sq_ft) OVER w, 0) AS price,
                   MIN(COALESCE(gross_sq_ft, 0)) OVER w AS smallest, category_id
            FROM sale
            WHERE sale_price >= 10000 AND category_id IN (5, 7, 8, 14, 18, 25, 26)
              AND strpos(address, ',') = 0
            WINDOW w AS (PARTITION BY sale_date, sale_price, borough_id),
                   w_ordered AS (PARTITION BY sale_date, sale_price, borough_id ORDER BY sale_id)
        )
        SELECT neighborhood_name, EXTRACT(YEAR FROM sale_date)::int AS year, COUNT(*) AS deals,
               COUNT(price) FILTER (WHERE smallest > 0) AS priced,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price)
                   FILTER (WHERE smallest > 0) AS median
        FROM numbered JOIN neighborhood USING (neighborhood_id)
        WHERE n = 1 AND category_id IN (7, 14) AND EXTRACT(MONTH FROM sale_date) <= 9
          AND EXTRACT(YEAR FROM sale_date) IN (2025, 2026)
        GROUP BY 1, 2""")
    wide = rows.pivot(index="neighborhood_name", columns="year")
    ok = wide[(wide["deals"].min(axis=1) >= 10) & (wide["priced"].min(axis=1) >= 10)
              & wide["deals"].notna().all(axis=1)]
    price_up = ok["median"][2026] / ok["median"][2025] - 1
    heating = price_up[(price_up > 0) & (ok["deals"][2026] > ok["deals"][2025])]
    top = heating.sort_values(ascending=False).head(3)

    app = _open("Shortlist")
    tiles = {m.label: m.value for m in app.metric}
    assert tiles["Neighborhoods with enough deals"] == f"{len(ok):,}"
    assert tiles["🔥 Heating"] == f"{len(heating):,}"
    values = [m.value for m in app.metric]
    for name in top.index:
        median = float(ok["median"][2026][name])
        assert f"${median:,.0f}" in values, name
        assert f"{int(ok['deals'][2026][name]):,}" in values, name
        assert f"{1_000_000 / median:,.0f}" in values, name


def test_shortlist_says_so_when_no_neighborhood_qualifies(engine):
    app = _open("Shortlist")
    app = app.sidebar.selectbox[0].set_value("Offices").run()
    assert not app.exception
    assert any("nothing to shortlist" in i.value for i in app.info)
