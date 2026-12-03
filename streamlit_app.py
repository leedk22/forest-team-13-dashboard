"""The dashboard's screens. Run it with:  streamlit run streamlit_app.py

Every query lives in dashboard/metrics.py and every chart is drawn with
dashboard/charts.py, as design.md draws it.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

st.set_page_config(page_title="NYC acquisitions", layout="wide")

BOROUGH_ORDER = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_years():
    return metrics.price_per_sq_ft_by_year(db.get_engine())


@st.cache_data(ttl=600)
def load_recovery():
    boroughs = metrics.borough_recovery(db.get_engine())
    return boroughs.set_index("borough_name").loc[BOROUGH_ORDER].reset_index()


def fraction_change(now: float, then: float) -> float:
    """Change as a fraction: 0.163 means up 16.3%."""
    return (now - then) / then


def signed_percent(value: float) -> str:
    """A change as the table writes it: "+16.3%", or why there is none."""
    return metrics.NOT_ENOUGH_DEALS if pd.isna(value) else f"{value:+.1f}%"


def name_list(names: list[str]) -> str:
    """Names as a phrase: "Queens", "Manhattan and Queens", "A, B and C"."""
    if len(names) < 2:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def recovery_takeaway(boroughs: pd.DataFrame) -> str:
    """Question 6 in a sentence: how many boroughs landed on each verdict."""
    parts = []
    for verdict, phrase in [
        ("recovered", "recovered"), ("partly", "partly recovered"),
        ("not recovered", "not recovered"),
        (metrics.NOT_ENOUGH_DEALS, "without enough deals to judge"),
    ]:
        names = list(boroughs.loc[boroughs["verdict"] == verdict, "borough_name"])
        if names:
            verb = "is" if len(names) == 1 else "are"
            parts.append(f"{name_list(names)} {verb} {phrase}")
    return "; ".join(parts)


def borough_table(boroughs: pd.DataFrame) -> None:
    """Question 5: each borough's 2026 beside its 2023, with the verdict."""
    table = pd.DataFrame({
        "Borough": boroughs["borough_name"],
        "Deals 2023": boroughs["deals_2023"],
        "Deals 2026": boroughs["deals_2026"],
        "Deal change": boroughs["deals_change_pct"].map(signed_percent),
        "$/sq ft 2023": boroughs["median_2023"].round(),
        "$/sq ft 2026": boroughs["median_2026"].round(),
        "Price change": boroughs["price_change_pct"].map(signed_percent),
        "Verdict": boroughs["verdict"].str.capitalize(),
    })
    counts = st.column_config.NumberColumn(format="localized")
    # A Styler writes $1,234 on screen while the column stays a sortable number.
    money = {"$/sq ft 2023": "${:,.0f}", "$/sq ft 2026": "${:,.0f}"}
    st.dataframe(
        table.style.format(money, na_rep="\u2013"), hide_index=True, width="stretch",
        column_config={"Deals 2023": counts, "Deals 2026": counts},
    )


def real_sale_note() -> None:
    """The note every screen ends with (AC-6)."""
    st.divider()
    st.markdown("**How we count a real sale**")
    st.caption(
        "A price of at least \\$10,000, whole buildings and land only, and one deal "
        "counted once. The sales data cannot show rents or returns."
    )


def overview(boroughs: pd.DataFrame, then: pd.Series, now: pd.Series) -> None:
    """The takeaway and headline numbers: 2026 against 2023."""
    deals_change = fraction_change(now["deals"], then["deals"])
    price_change = fraction_change(now["median_price_per_sq_ft"], then["median_price_per_sq_ft"])

    charts.takeaway(
        recovery_takeaway(boroughs),
        "2026 against 2023, 1 January to 30 September, all property types. Deals count "
        "all five types; price is the building median price per square foot.",
    )
    charts.kpi_row([
        {"label": "2026 deals", "value": now["deals"], "kind": "count",
         "delta": now["deals"] - then["deals"], "versus": "vs 2023"},
        {"label": "Deals vs 2023", "value": deals_change, "kind": "percent"},
        {"label": "2026 median price per sq ft", "value": now["median_price_per_sq_ft"],
         "kind": "money",
         "delta": now["median_price_per_sq_ft"] - then["median_price_per_sq_ft"],
         "versus": "vs 2023"},
        {"label": "Price per sq ft vs 2023", "value": price_change, "kind": "percent"},
    ])


def verdict_section(boroughs: pd.DataFrame) -> None:
    """Question 6: is the market back, borough by borough?"""
    recovered = int((boroughs["verdict"] == "recovered").sum())
    charts.headline(
        f"{recovered} of {len(boroughs)} boroughs have fully recovered",
        "Recovery verdict, 2026 against 2023, 1 January to 30 September, all property "
        "types. Recovered: deal count (all five types) and building median price per "
        "square foot both at or above 2023. Partly: one of the two. Not recovered: "
        f"neither. No verdict with fewer than {metrics.MIN_DEALS} deals, or priced deals, "
        "in either year.",
    )
    charts.verdict_row(
        [(b.borough_name, b.verdict.capitalize()) for b in boroughs.itertuples()]
    )


def trend_sections(years: pd.DataFrame, then: pd.Series, now: pd.Series) -> None:
    """Question 4: deals and price for each year."""
    period = "1 January to 30 September of each year"
    charts.headline(
        f"Deals went from {then['deals']:,.0f} in 2023 to {now['deals']:,.0f} in 2026",
        f"Deal count, all five property types, {period}.",
    )
    charts.show(charts.trend_line(years, "year", "deals", kind="count"))
    charts.headline(
        f"Median price per square foot went from {charts.fmt(then['median_price_per_sq_ft'], 'money')} "
        f"to {charts.fmt(now['median_price_per_sq_ft'], 'money')}",
        f"Building median price per square foot (vacant land left out), {period}.",
    )
    charts.show(charts.trend_line(years, "year", "median_price_per_sq_ft", kind="money"))


def borough_headline(boroughs: pd.DataFrame) -> str:
    """Question 5 in a sentence, counting only boroughs with enough deals."""
    with_deals = boroughs[boroughs["deals_change_pct"].notna()]
    with_price = boroughs[boroughs["price_change_pct"].notna()]
    more_deals = int((with_deals["deals_change_pct"] >= 0).sum())
    higher_price = int((with_price["price_change_pct"] >= 0).sum())
    sentence = (
        f"{more_deals} of {len(with_deals)} boroughs have at least as many deals as in 2023; "
        f"{higher_price} of {len(with_price)} are at or above their 2023 price"
    )
    left_out = list(boroughs.loc[boroughs["price_change_pct"].isna(), "borough_name"])
    if left_out:
        sentence += f" (not enough deals to compare: {name_list(left_out)})"
    return sentence


def borough_section(boroughs: pd.DataFrame) -> None:
    """Question 5: each borough, 2026 against 2023."""
    charts.headline(
        borough_headline(boroughs),
        "Each borough, 2026 against 2023, 1 January to 30 September. Deals count all "
        "five property types; price is the building median price per square foot.",
    )
    borough_table(boroughs)


def market_recovery() -> None:
    """Screen 1: has the market bounced back since 2023?"""
    st.title("Market recovery")
    years = load_years()
    by_year = years.set_index("year")
    then, now = by_year.loc[2023], by_year.loc[2026]
    boroughs = load_recovery()

    overview(boroughs, then, now)
    verdict_section(boroughs)
    trend_sections(years, then, now)
    borough_section(boroughs)
    real_sale_note()


market_recovery()
