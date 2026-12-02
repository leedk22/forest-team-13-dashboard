"""Mockup of the four dashboard screens, with made-up numbers.

Run it with:  streamlit run mockup.py
It never connects to the database. Figures that the spec states (deal counts
per year, property type changes, shares) are used as written; everything else
is invented to look plausible. design.md draws each screen.
"""

import pandas as pd
import streamlit as st

from dashboard import charts

st.set_page_config(page_title="NYC acquisitions (mockup)", layout="wide")

BOROUGHS = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]
TYPES = ["Walk-ups", "Elevator buildings", "Offices", "Warehouses", "Vacant land"]
YEARS = ["2023", "2024", "2025", "2026"]
NOTE = (
    "**How we count a real sale:** price of at least $10,000, whole buildings "
    "and land only, one deal counted once. The sales data cannot show rents "
    "or returns."
)
PERIOD = "January to September of each year"

NEIGHBORHOODS = pd.DataFrame(
    {
        "Neighborhood": ["Astoria", "Bushwick", "Sunset Park", "Harlem", "Inwood",
                         "Long Island City", "Mott Haven", "St. George",
                         "Flatbush", "Midtown West"],
        "Borough": ["Queens", "Brooklyn", "Brooklyn", "Manhattan", "Manhattan",
                    "Queens", "Bronx", "Staten Island", "Brooklyn", "Manhattan"],
        "Price change": [0.18, 0.12, 0.09, 0.07, -0.02, -0.04, -0.09, -0.11, 0.06, 0.03],
        "Deal change": [0.15, 0.10, 0.04, 0.02, -0.06, -0.08, -0.12, -0.05, -0.07, 0.00],
    }
)


def direction(price: float, deals: float) -> str:
    if price > 0 and deals > 0:
        return "heating"
    if price < 0 and deals < 0:
        return "cooling"
    if price > 0 and deals < 0:
        return "price up, deals down"
    if price < 0 and deals > 0:
        return "deals up, price down"
    return "no label"


NEIGHBORHOODS["Direction"] = [
    direction(p, d) for p, d in zip(NEIGHBORHOODS["Price change"], NEIGHBORHOODS["Deal change"])
]

st.sidebar.title("NYC acquisitions")
screen = st.sidebar.radio(
    "Screen",
    ["1. Market recovery", "2. Neighborhood momentum", "3. Property mix", "4. Best value"],
)
st.sidebar.divider()


def screen_one() -> None:
    st.sidebar.selectbox("Property type", ["All types"] + TYPES)
    charts.headline(
        "Manhattan and Brooklyn are back above 2023; the Bronx is not",
        f"Deals and median price per square foot, {PERIOD}, 2023 to 2026.",
    )
    charts.kpi_row([
        {"label": "2026 deals", "value": 2131, "kind": "count", "delta": 299, "versus": "vs 2023"},
        {"label": "Change in deals vs 2023", "value": 0.163, "kind": "percent"},
        {"label": "2026 median price per sq ft", "value": 430, "kind": "money", "delta": 50, "versus": "vs 2023"},
        {"label": "Change in price vs 2023", "value": 0.132, "kind": "percent"},
    ])

    charts.headline("Three of five boroughs have recovered", "Verdict per borough, 2026 against 2023.")
    charts.verdict_row([
        ("Manhattan", "Recovered"), ("Brooklyn", "Recovered"), ("Queens", "Recovered"),
        ("Bronx", "Not recovered"), ("Staten Island", "Partly"),
    ])

    left, right = st.columns(2)
    deals = pd.DataFrame({"Year": YEARS, "Deals": [1832, 1855, 1979, 2131]})
    price = pd.DataFrame({"Year": YEARS, "Price": [380, 395, 410, 430]})
    with left:
        charts.headline("Deals are up 16.3% since 2023", f"Closed deals, {PERIOD}.")
        charts.show(charts.trend_line(deals, "Year", "Deals", "count"))
    with right:
        charts.headline("Price per square foot is up 13.2% since 2023",
                        f"Median price per square foot, buildings only, {PERIOD}.")
        charts.show(charts.trend_line(price, "Year", "Price", "money"))

    charts.headline("Each borough, 2026 against 2023", f"Deals and median price per square foot, {PERIOD}.")
    st.dataframe(
        pd.DataFrame({
            "Borough": BOROUGHS,
            "Deals 2023": [310, 540, 520, 240, 222],
            "Deals 2026": [345, 612, 580, 215, 379],
            "Deal change": ["+11.3%", "+13.3%", "+11.5%", "-10.4%", "+70.7%"],
            "$/sq ft 2023": ["$812", "$402", "$361", "$214", "$198"],
            "$/sq ft 2026": ["$905", "$455", "$398", "$211", "$207"],
            "Price change": ["+11.5%", "+13.2%", "+10.2%", "-1.4%", "+4.5%"],
            "Verdict": ["Recovered", "Recovered", "Recovered", "Not recovered", "Partly"],
        }),
        hide_index=True, width="stretch",
    )


def screen_two() -> None:
    st.sidebar.selectbox("Borough", ["All boroughs"] + BOROUGHS)
    st.sidebar.selectbox("Property type", ["All types"] + TYPES)
    heating = int((NEIGHBORHOODS["Direction"] == "heating").sum())
    cooling = int((NEIGHBORHOODS["Direction"] == "cooling").sum())
    charts.headline(
        f"{heating} neighborhoods are heating and {cooling} are cooling",
        f"Change in median price per square foot and deals, {PERIOD}, 2026 against 2025.",
    )
    charts.kpi_row([
        {"label": "Heating", "value": 47, "kind": "count"},
        {"label": "Cooling", "value": 21, "kind": "count"},
        {"label": "Neighborhoods with enough deals", "value": 88, "kind": "count"},
    ])

    ranked = NEIGHBORHOODS.assign(
        Label=NEIGHBORHOODS["Neighborhood"] + " (" + NEIGHBORHOODS["Direction"] + ")"
    )
    charts.headline("Astoria leads on price, up 18.0%", "Change in median price per square foot, 2026 against 2025.")
    charts.show(charts.ranked_bar(ranked, "Label", "Price change", kind="percent"))

    charts.headline("Every neighborhood, both measures", "Neighborhoods with fewer than 10 deals read 'not enough deals'.")
    st.dataframe(
        NEIGHBORHOODS.assign(
            **{"Price change": NEIGHBORHOODS["Price change"].map("{:+.1%}".format),
               "Deal change": NEIGHBORHOODS["Deal change"].map("{:+.1%}".format)}
        ),
        hide_index=True, width="stretch",
    )


def screen_three() -> None:
    st.sidebar.selectbox("Borough", ["All boroughs"] + BOROUGHS)
    charts.headline(
        "Four of five property types are heating",
        f"Change in median price per square foot and deals, {PERIOD}, 2026 against 2025.",
    )
    charts.kpi_row([
        {"label": "Types gaining", "value": 4, "kind": "count"},
        {"label": "Types losing steam", "value": 0, "kind": "count"},
        {"label": "Largest share of deals (walk-ups)", "value": 0.58, "kind": "percent"},
    ])

    types = pd.DataFrame({
        "Type": ["Walk-ups (heating)", "Elevator buildings (heating)", "Offices (heating)",
                 "Warehouses (heating)", "Vacant land (price up, deals down)"],
        "Price change": [0.043, 0.063, 0.119, 0.075, 0.128],
    })
    charts.headline("Vacant land has risen most, up 12.8%, on 15.3% fewer deals",
                    "Change in median price per square foot, 2026 against 2025. Vacant land is per lot square foot.")
    charts.show(charts.ranked_bar(types, "Type", "Price change", kind="percent"))

    shares = {
        "2023": [0.594, 0.050, 0.085, 0.044, 0.227],
        "2024": [0.550, 0.063, 0.086, 0.045, 0.256],
        "2025": [0.568, 0.072, 0.083, 0.045, 0.232],
        "2026": [0.580, 0.088, 0.086, 0.061, 0.185],
    }
    year_col, compare_col = st.columns(2)
    year = year_col.selectbox("Year", YEARS, index=3)
    other = compare_col.selectbox("Compare with", ["None"] + [y for y in YEARS if y != year])
    now = pd.DataFrame({"Type": TYPES, "Share": shares[year]})
    if other == "None":
        charts.headline(f"Walk-ups are {shares[year][0]:.1%} of deals in {year}",
                        f"Share of deals by property type, {PERIOD}.")
        charts.show(charts.share_pie(now, "Type", "Share"))
    else:
        now["Change"] = [a - b for a, b in zip(shares[year], shares[other])]
        walk = now.loc[0, "Change"] * 100
        charts.headline(
            f"Walk-ups are {shares[year][0]:.1%} of deals in {year}, "
            + ("unchanged from " + other if round(walk, 1) == 0
               else f"{'up' if walk > 0 else 'down'} {abs(walk):.1f} points from {other}"),
            f"Share of deals by property type, {PERIOD}. Arrows show the change in points against {other}.",
        )
        charts.show(charts.share_pie(now, "Type", "Share", change="Change"))
        st.dataframe(
            pd.DataFrame({
                "Property type": TYPES,
                other: [f"{v:.1%}" for v in shares[other]],
                year: [f"{v:.1%}" for v in shares[year]],
                "Change": [charts.points(c) for c in now["Change"]],
            }),
            hide_index=True, width="stretch",
        )


def screen_four() -> None:
    borough = st.sidebar.selectbox("Borough", BOROUGHS, index=1)
    st.sidebar.selectbox("Property type", TYPES)
    hood = st.sidebar.selectbox("Neighborhood", ["Bushwick", "Sunset Park", "Flatbush", "Greenpoint"])
    charts.headline(
        f"In {borough}, Flatbush buys the most space per $1 million",
        f"Square feet per $1 million, {PERIOD} 2026, neighborhoods with at least 10 deals.",
    )
    charts.kpi_row([
        {"label": "Best: square feet per $1 million", "value": 3400, "kind": "count"},
        {"label": f"{borough} median price per sq ft", "value": 455, "kind": "money"},
        {"label": f"{hood} gap vs {borough}", "value": -0.082, "kind": "percent"},
    ])

    value = pd.DataFrame({
        "Neighborhood": ["Flatbush", "Sunset Park", "Bushwick", "Greenpoint", "Park Slope"],
        "Space": [3400, 2900, 2450, 2100, 1700],
    })
    charts.headline("Flatbush gives 3,400 sq ft per $1 million", "Higher means more space for the money.")
    charts.show(charts.ranked_bar(value, "Neighborhood", "Space", kind="count"))

    charts.headline(f"{hood} is 8.2% cheaper than {borough}",
                    f"{hood} median price per square foot against {borough}, same property type, 2026.")

    trend = pd.DataFrame({"Year": YEARS, "Price": [390, 405, 418, 418]})
    charts.headline(f"{hood} price per square foot is up 7.2% since 2023",
                    f"Median price per square foot in {hood}, {PERIOD}.")
    charts.show(charts.trend_line(trend, "Year", "Price", "money"))


st.warning("Mockup: made-up numbers")
{"1": screen_one, "2": screen_two, "3": screen_three, "4": screen_four}[screen[0]]()
st.divider()
st.caption(NOTE)
