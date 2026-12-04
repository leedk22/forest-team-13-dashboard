"""The data layer: one function for each figure the dashboard shows.

Each function takes the database engine and returns a small DataFrame. The
heavy work (joining, filtering, adding up) happens in SQL on the server, so
only the finished numbers travel to the app. Queries on the course server
stop after 30 seconds; aggregating in SQL keeps them well under that.

The screens in streamlit_app.py call these functions; the tests in tests/
call the same functions and check their answers against the database.

Add one function here for each figure your spec defines.
"""

import pandas as pd
import sqlalchemy
from sqlalchemy import text


def read_sql(engine: sqlalchemy.Engine, sql: str, params: dict | None = None) -> pd.DataFrame:
    """Run one read-only query and hand back the rows.

    Values from filters go in `params` (written `:name` in the SQL), never
    pasted into the SQL text.
    """
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def about(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """What this database is, in one row. Every course database has it."""
    return read_sql(engine, "SELECT display_name, description, granularity FROM meta.about")


# A real sale: $10,000 or more, a whole building or land (not a condo or co-op
# unit), and no comma in the address (a comma marks one apartment or floor sold
# out of a larger building). Rows with the same sale date, sale price and
# borough are one deal; it takes the neighborhood and property type of its
# first property, the row with the lowest sale_id.
MIN_SALE_PRICE = 10000
_PRICE_TEST = f"sale_price >= {MIN_SALE_PRICE}"

_DEALS_SQL = """
    WITH real_sales AS (
        SELECT sale_id, sale_date, sale_price, borough_id, neighborhood_id,
               category_id, gross_sq_ft, land_sq_ft
        FROM sale
        WHERE sale_price >= 10000
          AND category_id IN (5, 7, 8, 14, 18, 25, 26)
          AND address NOT LIKE '%,%'
    ),
    grouped AS (
        SELECT sale_date, sale_price, borough_id,
               MIN(sale_id)      AS first_sale_id,
               COUNT(*)          AS property_rows,
               SUM(gross_sq_ft)  AS gross_sq_ft,
               SUM(land_sq_ft)   AS land_sq_ft
        FROM real_sales
        GROUP BY sale_date, sale_price, borough_id
    ),
    deals AS (
        SELECT g.first_sale_id, g.sale_date, g.sale_price, g.borough_id,
               r.neighborhood_id, r.category_id, g.property_rows,
               g.gross_sq_ft, g.land_sq_ft
        FROM grouped g
        JOIN real_sales r ON r.sale_id = g.first_sale_id
    )
"""


def deals(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Every real deal, one row each (spec: Deal).

    Real sales only: price of $10,000 or more, whole buildings and land
    (category_id 5, 7, 8, 14, 18, 25, 26), no comma in the address. Rows with
    the same sale date, sale price and borough are one deal. A deal takes the
    neighborhood and property type of its first property (lowest sale_id).

    Columns: first_sale_id, sale_date, sale_price, borough_id,
    neighborhood_id, category_id, property_rows (rows in the deal),
    gross_sq_ft and land_sq_ft (totals across the deal's rows).
    """
    return read_sql(engine, _DEALS_SQL + "SELECT * FROM deals ORDER BY first_sale_id")


def deal_counts_by_year(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Deals per year for 1 January to 30 September (spec: Deal count).

    Columns: year, deals. One row per year, 2023 to 2026.
    """
    return read_sql(
        engine,
        _DEALS_SQL
        + """
        SELECT EXTRACT(YEAR FROM sale_date)::int AS year, COUNT(*) AS deals
        FROM deals
        WHERE EXTRACT(MONTH FROM sale_date) <= 9
        GROUP BY 1
        ORDER BY 1
        """,
    )


# Price per square foot (spec: Price per square foot (deal)). Buildings are
# priced on floor area (gross_sq_ft), vacant land (category_id 5, 26) on lot
# area (land_sq_ft). If any property in a deal has that area missing or 0,
# the deal gets no price per square foot but still counts as a deal. The
# check is made row by row: the deal totals above skip blank areas, so using
# them alone would price a part-missing deal on too small an area.
_PRICED_SQL = (
    _DEALS_SQL.rstrip()
    + """,
    area_check AS (
        SELECT sale_date, sale_price, borough_id,
               BOOL_OR(COALESCE(gross_sq_ft, 0) = 0) AS floor_area_missing,
               BOOL_OR(COALESCE(land_sq_ft, 0) = 0)  AS lot_area_missing
        FROM real_sales
        GROUP BY sale_date, sale_price, borough_id
    ),
    priced AS (
        SELECT d.*,
               CASE WHEN d.category_id IN (5, 26) THEN 'lot' ELSE 'floor' END AS area_basis,
               CASE
                   WHEN d.category_id IN (5, 26) THEN
                       CASE WHEN a.lot_area_missing THEN NULL
                            ELSE d.sale_price / d.land_sq_ft END
                   ELSE
                       CASE WHEN a.floor_area_missing THEN NULL
                            ELSE d.sale_price / d.gross_sq_ft END
               END AS price_per_sq_ft
        FROM deals d
        JOIN area_check a USING (sale_date, sale_price, borough_id)
    )
"""
)


def deal_price_per_sq_ft(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Every real deal with its price per square foot (spec: Price per square foot (deal)).

    Columns: first_sale_id, sale_date, sale_price, borough_id, category_id,
    area_basis ('floor' for buildings, 'lot' for vacant land) and
    price_per_sq_ft (empty when a property in the deal has no area).
    """
    return read_sql(
        engine,
        _PRICED_SQL
        + """
        SELECT first_sale_id, sale_date, sale_price, borough_id, category_id,
               area_basis, price_per_sq_ft
        FROM priced
        ORDER BY first_sale_id
        """,
    )


def price_per_sq_ft_by_year(
    engine: sqlalchemy.Engine,
    borough_id: int | None = None,
    category_ids: tuple[int, ...] | None = None,
) -> pd.DataFrame:
    """Deals and building median price per square foot per year, 1 Jan to 30 Sep
    (spec: Deal count (period), Median price per square foot (period)).

    All boroughs, or one when borough_id is given. Deals count all five
    property types; the median uses buildings only (category_id 7, 8, 14, 18,
    25), since vacant land is priced per lot square foot, a different measure.

    category_ids is the property type chosen on the screen, as in
    borough_recovery: None for all five types (deals over all five, median
    over buildings only), or one type's category_ids (deals and median over
    that type only; vacant land is priced per lot square foot).

    Columns: year, deals, priced_deals (deals in the median with a price per
    square foot), median_price_per_sq_ft.
    """
    all_types = (5, 7, 8, 14, 18, 25, 26)
    deal_ids = list(all_types if category_ids is None else category_ids)
    price_ids = list(BUILDING_CATEGORY_IDS if category_ids is None else category_ids)
    return read_sql(
        engine,
        _PRICED_SQL
        + """
        SELECT EXTRACT(YEAR FROM sale_date)::int AS year,
               COUNT(*) FILTER (WHERE category_id = ANY(:deal_ids)) AS deals,
               COUNT(price_per_sq_ft) FILTER (
                   WHERE category_id = ANY(:price_ids)) AS priced_deals,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price_per_sq_ft) FILTER (
                   WHERE category_id = ANY(:price_ids)) AS median_price_per_sq_ft
        FROM priced
        WHERE EXTRACT(MONTH FROM sale_date) <= 9
          AND (CAST(:borough_id AS int) IS NULL OR borough_id = CAST(:borough_id AS int))
        GROUP BY 1
        ORDER BY 1
        """,
        {"borough_id": borough_id, "deal_ids": deal_ids, "price_ids": price_ids},
    )


# Spec: a change or verdict needs at least 10 deals in each period.
MIN_DEALS = 10
NOT_ENOUGH_DEALS = "not enough deals"
# Buildings: walk-ups (7, 14), elevator buildings (8), offices (18), warehouses (25).
BUILDING_CATEGORY_IDS = (7, 8, 14, 18, 25)


def boroughs(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """The boroughs a filter can choose: borough_id and borough_name."""
    return read_sql(engine, "SELECT borough_id, borough_name FROM borough ORDER BY borough_id")


def borough_recovery(
    engine: sqlalchemy.Engine, category_ids: tuple[int, ...] | None = None,
    min_price: int = MIN_SALE_PRICE,
) -> pd.DataFrame:
    """How each borough's 2026 compares with 2023, and the recovery verdict
    (spec: Change (%), Recovery verdict). Both periods are 1 Jan to 30 Sep.

    category_ids is the property type chosen on the screen: None for all five
    property types (deal count over all five, median price per square foot
    over buildings only), or the category_ids of one type, for example
    (7, 14) for walk-ups (deals and median over that type only; vacant land
    is priced per lot square foot).

    One row per borough (five rows). Columns: borough_id, borough_name,
    deals_2023, deals_2026, priced_2023, priced_2026 (deals with a price per
    square foot), median_2023, median_2026, deals_change_pct and
    price_change_pct (percent, 12.5 means +12.5%; empty when there are not
    enough deals), and verdict: "recovered" (deals and median both at or
    above 2023), "partly" (one), "not recovered" (neither), or
    "not enough deals" (a period has fewer than 10 deals, or fewer than 10
    with a price per square foot).

    min_price is the smallest price that counts as a real sale: $10,000 in
    the spec, higher on the Proof trail's stricter test.
    """
    all_types = (5, 7, 8, 14, 18, 25, 26)
    # No type chosen: deals count all five types, the median uses buildings only.
    # A type chosen: both use that type's deals.
    # Only None means "all types": an empty choice matches no deals.
    deal_ids = list(all_types if category_ids is None else category_ids)
    price_ids = list(BUILDING_CATEGORY_IDS if category_ids is None else category_ids)
    per_year = read_sql(
        engine,
        # int() keeps anything but a whole number out of the SQL text.
        _PRICED_SQL.replace(_PRICE_TEST, f"sale_price >= {int(min_price)}")
        + """
        SELECT borough_id,
               EXTRACT(YEAR FROM sale_date)::int AS year,
               COUNT(*) FILTER (WHERE category_id = ANY(:deal_ids)) AS deals,
               COUNT(price_per_sq_ft) FILTER (WHERE category_id = ANY(:price_ids)) AS priced,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price_per_sq_ft)
                   FILTER (WHERE category_id = ANY(:price_ids)) AS median
        FROM priced
        WHERE EXTRACT(MONTH FROM sale_date) <= 9
          AND EXTRACT(YEAR FROM sale_date) IN (2023, 2026)
        GROUP BY 1, 2
        """,
        {"deal_ids": deal_ids, "price_ids": price_ids},
    )
    names = read_sql(engine, "SELECT borough_id, borough_name FROM borough")

    result = names.copy()
    for year in (2023, 2026):
        one_year = per_year[per_year["year"] == year].set_index("borough_id")
        result[f"deals_{year}"] = result["borough_id"].map(one_year["deals"]).fillna(0).astype(int)
        result[f"priced_{year}"] = result["borough_id"].map(one_year["priced"]).fillna(0).astype(int)
        result[f"median_{year}"] = result["borough_id"].map(one_year["median"]).astype(float)

    enough_deals = (result["deals_2023"] >= MIN_DEALS) & (result["deals_2026"] >= MIN_DEALS)
    enough_prices = (result["priced_2023"] >= MIN_DEALS) & (result["priced_2026"] >= MIN_DEALS)
    result["deals_change_pct"] = (
        (result["deals_2026"] - result["deals_2023"]) / result["deals_2023"] * 100
    ).where(enough_deals)
    result["price_change_pct"] = (
        (result["median_2026"] - result["median_2023"]) / result["median_2023"] * 100
    ).where(enough_deals & enough_prices)

    levels_at_or_above_2023 = (result["deals_2026"] >= result["deals_2023"]).astype(int) + (
        result["median_2026"] >= result["median_2023"]
    ).astype(int)
    result["verdict"] = levels_at_or_above_2023.map(
        {2: "recovered", 1: "partly", 0: "not recovered"}
    ).where(enough_deals & enough_prices, NOT_ENOUGH_DEALS)
    return result.sort_values("borough_id").reset_index(drop=True)


# Spec: Direction labels, for neighborhoods and property types.
HEATING = "heating"
COOLING = "cooling"
DEALS_UP_PRICE_DOWN = "deals up on falling price"
PRICE_UP_DEALS_DOWN = "price up on falling deals"


def direction_label(price_change_pct: float, deals_change_pct: float) -> str | None:
    """The Direction label from the two changes (spec: Direction).

    None (no label) when either change is empty ("not enough deals") or
    exactly zero.
    """
    if pd.isna(price_change_pct) or pd.isna(deals_change_pct):
        return None
    if price_change_pct == 0 or deals_change_pct == 0:
        return None
    if price_change_pct > 0:
        return HEATING if deals_change_pct > 0 else PRICE_UP_DEALS_DOWN
    return DEALS_UP_PRICE_DOWN if deals_change_pct > 0 else COOLING


def neighborhood_change(
    engine: sqlalchemy.Engine,
    borough_id: int | None = None,
    category_ids: tuple[int, ...] | None = None,
) -> pd.DataFrame:
    """How each neighborhood's 2026 compares with 2025, and its Direction label
    (spec: Change (%), Direction; questions 1-3). Both periods are 1 Jan to 30 Sep.

    borough_id narrows to one borough (None for all). category_ids is the
    property type chosen on the screen, as in borough_recovery: None for all
    five types (deals over all five, median over buildings only).

    One row per neighborhood with a deal in either period. Columns:
    neighborhood_id, neighborhood_name, borough_id, deals_2025, deals_2026,
    priced_2025, priced_2026 (deals with a price per square foot),
    median_2025, median_2026, qualifies (at least 10 deals and 10 priced deals
    in both periods), deals_change_pct (percent; empty unless there are at
    least 10 deals in both periods), price_change_pct (percent; empty unless
    the neighborhood qualifies), and label (one of the four Direction labels,
    or None).
    """
    all_types = (5, 7, 8, 14, 18, 25, 26)
    deal_ids = list(all_types if category_ids is None else category_ids)
    price_ids = list(BUILDING_CATEGORY_IDS if category_ids is None else category_ids)
    result = read_sql(
        engine,
        _PRICED_SQL
        + """,
        per_year AS (
            SELECT neighborhood_id,
                   EXTRACT(YEAR FROM sale_date)::int AS year,
                   COUNT(*) FILTER (WHERE category_id = ANY(:deal_ids)) AS deals,
                   COUNT(price_per_sq_ft) FILTER (WHERE category_id = ANY(:price_ids)) AS priced,
                   PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price_per_sq_ft)
                       FILTER (WHERE category_id = ANY(:price_ids)) AS median
            FROM priced
            WHERE EXTRACT(MONTH FROM sale_date) <= 9
              AND EXTRACT(YEAR FROM sale_date) IN (2025, 2026)
              AND (CAST(:borough_id AS int) IS NULL OR borough_id = CAST(:borough_id AS int))
            GROUP BY 1, 2
        )
        SELECT n.neighborhood_id, n.neighborhood_name, n.borough_id,
               COALESCE(MAX(p.deals)  FILTER (WHERE p.year = 2025), 0) AS deals_2025,
               COALESCE(MAX(p.deals)  FILTER (WHERE p.year = 2026), 0) AS deals_2026,
               COALESCE(MAX(p.priced) FILTER (WHERE p.year = 2025), 0) AS priced_2025,
               COALESCE(MAX(p.priced) FILTER (WHERE p.year = 2026), 0) AS priced_2026,
               MAX(p.median) FILTER (WHERE p.year = 2025) AS median_2025,
               MAX(p.median) FILTER (WHERE p.year = 2026) AS median_2026
        FROM per_year p
        JOIN neighborhood n USING (neighborhood_id)
        GROUP BY 1, 2, 3
        HAVING SUM(p.deals) > 0
        ORDER BY n.neighborhood_name
        """,
        {"deal_ids": deal_ids, "price_ids": price_ids, "borough_id": borough_id},
    )
    for col in ("deals_2025", "deals_2026", "priced_2025", "priced_2026"):
        result[col] = result[col].astype(int)
    for col in ("median_2025", "median_2026"):
        result[col] = result[col].astype(float)

    result["qualifies"] = (
        result[["deals_2025", "deals_2026", "priced_2025", "priced_2026"]].min(axis=1) >= MIN_DEALS
    )
    # AC-4: a deal change needs 10 deals in each year; only the price change
    # (and so the label) also needs 10 priced deals in each year.
    enough_deals = result[["deals_2025", "deals_2026"]].min(axis=1) >= MIN_DEALS
    result["deals_change_pct"] = (
        (result["deals_2026"] - result["deals_2025"]) / result["deals_2025"] * 100
    ).where(enough_deals)
    result["price_change_pct"] = (
        (result["median_2026"] - result["median_2025"]) / result["median_2025"] * 100
    ).where(result["qualifies"])
    result["label"] = [
        direction_label(p, d)
        for p, d in zip(result["price_change_pct"], result["deals_change_pct"])
    ]
    return result.reset_index(drop=True)


# Spec: the five property types, as groups of category_id.
PROPERTY_TYPES = {
    "Walk-ups": (7, 14),
    "Elevator buildings": (8,),
    "Offices": (18,),
    "Warehouses": (25,),
    "Vacant land": (5, 26),
}

# SQL that names a deal's property type from its category_id. Built from the
# fixed table above, never from anything a viewer types.
_TYPE_SQL = "CASE " + " ".join(
    f"WHEN category_id IN ({', '.join(str(c) for c in ids)}) THEN '{name}'"
    for name, ids in PROPERTY_TYPES.items()
) + " END"


def property_type_change(
    engine: sqlalchemy.Engine, borough_id: int | None = None
) -> pd.DataFrame:
    """How each property type's 2026 compares with 2025, and its Direction label
    (spec: Change (%), Direction; questions 7 and 8). Both periods are 1 Jan to 30 Sep.

    borough_id narrows to one borough (None for all). Each type uses its own
    deals for both figures: the median is over that type's deals with a price
    per square foot (vacant land per lot square foot).

    One row per property type, in the order of PROPERTY_TYPES (five rows).
    Columns: property_type, deals_2025, deals_2026, priced_2025, priced_2026,
    median_2025, median_2026, qualifies (at least 10 deals and 10 priced deals
    in both periods), deals_change_pct (percent; empty unless there are at
    least 10 deals in both periods), price_change_pct (percent; empty unless
    the type qualifies), and label (one of the four Direction labels, or None).
    """
    per_year = read_sql(
        engine,
        _PRICED_SQL
        + f"""
        SELECT {_TYPE_SQL} AS property_type,
               EXTRACT(YEAR FROM sale_date)::int AS year,
               COUNT(*) AS deals,
               COUNT(price_per_sq_ft) AS priced,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price_per_sq_ft) AS median
        FROM priced
        WHERE EXTRACT(MONTH FROM sale_date) <= 9
          AND EXTRACT(YEAR FROM sale_date) IN (2025, 2026)
          AND (CAST(:borough_id AS int) IS NULL OR borough_id = CAST(:borough_id AS int))
        GROUP BY 1, 2
        """,
        {"borough_id": borough_id},
    )
    result = pd.DataFrame({"property_type": list(PROPERTY_TYPES)})
    for year in (2025, 2026):
        one_year = per_year[per_year["year"] == year].set_index("property_type")
        result[f"deals_{year}"] = result["property_type"].map(one_year["deals"]).fillna(0).astype(int)
        result[f"priced_{year}"] = result["property_type"].map(one_year["priced"]).fillna(0).astype(int)
        result[f"median_{year}"] = result["property_type"].map(one_year["median"]).astype(float)

    result["qualifies"] = (
        result[["deals_2025", "deals_2026", "priced_2025", "priced_2026"]].min(axis=1) >= MIN_DEALS
    )
    # AC-4: a deal change needs 10 deals in each year; only the price change
    # (and so the label) also needs 10 priced deals in each year.
    enough_deals = result[["deals_2025", "deals_2026"]].min(axis=1) >= MIN_DEALS
    result["deals_change_pct"] = (
        (result["deals_2026"] - result["deals_2025"]) / result["deals_2025"] * 100
    ).where(enough_deals)
    result["price_change_pct"] = (
        (result["median_2026"] - result["median_2025"]) / result["median_2025"] * 100
    ).where(result["qualifies"])
    result["label"] = [
        direction_label(p, d)
        for p, d in zip(result["price_change_pct"], result["deals_change_pct"])
    ]
    return result


def property_type_shares(
    engine: sqlalchemy.Engine, year: int, compare_year: int | None = None
) -> pd.DataFrame:
    """Each property type's share of all deals in a year, 1 Jan to 30 Sep
    (spec: Share of deals, Change in share; question 9).

    year is 2023 to 2026. compare_year (another year, or None) adds each
    type's change in share against that year, in percentage points.

    One row per property type, in the order of PROPERTY_TYPES (five rows).
    Columns: property_type, deals, share_pct (percent, 58.0 means 58.0%; the
    five rows add up to 100). With compare_year also: compare_share_pct and
    share_change_points (share_pct minus compare_share_pct).
    """
    years = [year] if compare_year is None else [year, compare_year]
    per_year = read_sql(
        engine,
        _DEALS_SQL
        + f"""
        SELECT {_TYPE_SQL} AS property_type,
               EXTRACT(YEAR FROM sale_date)::int AS year,
               COUNT(*) AS deals
        FROM deals
        WHERE EXTRACT(MONTH FROM sale_date) <= 9
          AND EXTRACT(YEAR FROM sale_date) = ANY(:years)
        GROUP BY 1, 2
        """,
        {"years": years},
    )
    deal_counts = {}  # year -> deals per property type, in PROPERTY_TYPES order
    for y in years:
        counts = per_year[per_year["year"] == y].set_index("property_type")["deals"]
        deal_counts[y] = counts.reindex(list(PROPERTY_TYPES)).fillna(0).astype(int)
    share_pct = {y: counts / counts.sum() * 100 for y, counts in deal_counts.items()}

    result = pd.DataFrame({"property_type": list(PROPERTY_TYPES)})
    result["deals"] = deal_counts[year].to_numpy()
    result["share_pct"] = share_pct[year].to_numpy()
    if compare_year is not None:
        result["compare_share_pct"] = share_pct[compare_year].to_numpy()
        result["share_change_points"] = result["share_pct"] - result["compare_share_pct"]
    return result


# Best value (spec: Square feet per $1 million, Gap vs borough; questions
# 10-12). Always for one property type: buildings are priced per floor square
# foot and vacant land per lot square foot, so types are never mixed here.
BEST_VALUE_YEAR = 2026


def best_value_ranking(
    engine: sqlalchemy.Engine,
    borough_id: int,
    category_ids: tuple[int, ...],
    year: int = BEST_VALUE_YEAR,
) -> pd.DataFrame:
    """Neighborhoods of one borough ranked by square feet per $1 million, for
    one property type, 1 Jan to 30 Sep of `year` (spec: Square feet per $1
    million; question 10).

    Only neighborhoods with at least 10 deals with a price per square foot are
    ranked. Columns: rank (1 = most space per dollar), neighborhood_id,
    neighborhood_name, deals, priced_deals, median_price_per_sq_ft,
    sq_ft_per_million (1,000,000 / median).
    """
    result = read_sql(
        engine,
        _PRICED_SQL
        + """
        SELECT p.neighborhood_id, n.neighborhood_name,
               COUNT(*) AS deals,
               COUNT(p.price_per_sq_ft) AS priced_deals,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY p.price_per_sq_ft)
                   AS median_price_per_sq_ft
        FROM priced p
        JOIN neighborhood n USING (neighborhood_id)
        WHERE EXTRACT(MONTH FROM p.sale_date) <= 9
          AND EXTRACT(YEAR FROM p.sale_date) = :year
          AND p.borough_id = :borough_id
          AND p.category_id = ANY(:category_ids)
        GROUP BY 1, 2
        HAVING COUNT(p.price_per_sq_ft) >= :min_deals
        """,
        {"year": year, "borough_id": borough_id,
         "category_ids": list(category_ids), "min_deals": MIN_DEALS},
    )
    result["median_price_per_sq_ft"] = result["median_price_per_sq_ft"].astype(float)
    result["sq_ft_per_million"] = 1_000_000 / result["median_price_per_sq_ft"]
    result = result.sort_values("sq_ft_per_million", ascending=False).reset_index(drop=True)
    result.insert(0, "rank", range(1, len(result) + 1))
    return result


def gap_vs_borough(
    engine: sqlalchemy.Engine,
    neighborhood_id: int,
    category_ids: tuple[int, ...],
    year: int = BEST_VALUE_YEAR,
) -> pd.DataFrame:
    """A neighborhood's median price per square foot against its borough's,
    same property type, 1 Jan to 30 Sep of `year` (spec: Gap vs borough;
    question 11).

    One row. Columns: neighborhood_id, neighborhood_name, borough_id, deals,
    priced_deals, neighborhood_median, borough_deals, borough_priced_deals
    (the deals behind borough_median), borough_median, and
    gap_pct (percent; negative means cheaper than the borough; empty when the
    neighborhood has fewer than 10 deals with a price per square foot).
    """
    result = read_sql(
        engine,
        _PRICED_SQL
        + """,
        chosen AS (
            SELECT neighborhood_id, neighborhood_name, borough_id
            FROM neighborhood WHERE neighborhood_id = :neighborhood_id
        ),
        period AS (
            SELECT * FROM priced
            WHERE EXTRACT(MONTH FROM sale_date) <= 9
              AND EXTRACT(YEAR FROM sale_date) = :year
              AND category_id = ANY(:category_ids)
              AND borough_id = (SELECT borough_id FROM chosen)
        )
        SELECT c.neighborhood_id, c.neighborhood_name, c.borough_id,
               COUNT(*) FILTER (WHERE p.neighborhood_id = c.neighborhood_id) AS deals,
               COUNT(p.price_per_sq_ft) FILTER (
                   WHERE p.neighborhood_id = c.neighborhood_id) AS priced_deals,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY p.price_per_sq_ft) FILTER (
                   WHERE p.neighborhood_id = c.neighborhood_id) AS neighborhood_median,
               COUNT(p.sale_date) AS borough_deals,
               COUNT(p.price_per_sq_ft) AS borough_priced_deals,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY p.price_per_sq_ft) AS borough_median
        FROM chosen c
        LEFT JOIN period p ON true
        GROUP BY 1, 2, 3
        """,
        {"neighborhood_id": neighborhood_id, "year": year,
         "category_ids": list(category_ids)},
    )
    for col in ("neighborhood_median", "borough_median"):
        result[col] = result[col].astype(float)
    result["gap_pct"] = (
        (result["neighborhood_median"] - result["borough_median"])
        / result["borough_median"] * 100
    ).where(result["priced_deals"] >= MIN_DEALS)
    return result


def neighborhood_price_by_year(
    engine: sqlalchemy.Engine,
    neighborhood_id: int,
    category_ids: tuple[int, ...],
) -> pd.DataFrame:
    """A neighborhood's deals and median price per square foot per year, for one
    property type, 1 Jan to 30 Sep (spec: Median price per square foot
    (period); question 12).

    Columns: year, deals, priced_deals, median_price_per_sq_ft. One row per
    year with a deal.
    """
    result = read_sql(
        engine,
        _PRICED_SQL
        + """
        SELECT EXTRACT(YEAR FROM sale_date)::int AS year,
               COUNT(*) AS deals,
               COUNT(price_per_sq_ft) AS priced_deals,
               PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price_per_sq_ft)
                   AS median_price_per_sq_ft
        FROM priced
        WHERE EXTRACT(MONTH FROM sale_date) <= 9
          AND neighborhood_id = :neighborhood_id
          AND category_id = ANY(:category_ids)
        GROUP BY 1
        ORDER BY 1
        """,
        {"neighborhood_id": neighborhood_id, "category_ids": list(category_ids)},
    )
    result["median_price_per_sq_ft"] = result["median_price_per_sq_ft"].astype(float)
    return result


def proof_trail(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """How every sale record comes down to real deals, over all dates (Proof trail).

    One row. Columns: all_rows (every sale record), priced_rows (price of
    $10,000 or more), type_rows (also in one of the five property types),
    building_rows (also no comma in the address, so no single-unit sales),
    deals (portfolio deals counted once), first_date and last_date.
    """
    types = "category_id IN (5, 7, 8, 14, 18, 25, 26)"
    return read_sql(
        engine,
        _DEALS_SQL
        + f"""
        SELECT COUNT(*) AS all_rows,
               COUNT(*) FILTER (WHERE {_PRICE_TEST}) AS priced_rows,
               COUNT(*) FILTER (WHERE {_PRICE_TEST} AND {types}) AS type_rows,
               (SELECT COUNT(*) FROM real_sales) AS building_rows,
               (SELECT COUNT(*) FROM deals) AS deals,
               MIN(sale_date) AS first_date,
               MAX(sale_date) AS last_date
        FROM sale
        """,
    )


def shortlist_candidates(
    engine: sqlalchemy.Engine, category_ids: tuple[int, ...]
) -> pd.DataFrame:
    """Neighborhoods that can go on the shortlist, for one property type.

    The rows of neighborhood_change with at least 10 deals and 10 priced deals
    in both 2025 and 2026, plus borough_name and sq_ft_per_million (2026).
    """
    hoods = neighborhood_change(engine, category_ids=category_ids)
    result = hoods[hoods["qualifies"]].reset_index(drop=True)
    names = boroughs(engine).set_index("borough_id")["borough_name"]
    result["borough_name"] = result["borough_id"].map(names)
    result["sq_ft_per_million"] = 1_000_000 / result["median_2026"]
    return result
