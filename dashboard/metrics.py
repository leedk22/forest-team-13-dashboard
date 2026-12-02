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
    raise NotImplementedError("Issue #12")


def deal_counts_by_year(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """Deals per year for 1 January to 30 September (spec: Deal count).

    Columns: year, deals. One row per year, 2023 to 2026.
    """
    raise NotImplementedError("Issue #12")
