"""The dashboard's screens. Run it with:  streamlit run streamlit_app.py

Every query lives in dashboard/metrics.py and every chart is drawn with
dashboard/charts.py, as design.md draws it.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import pandas as pd
import streamlit as st
from sqlalchemy import exc

from dashboard import charts, db, metrics

st.set_page_config(page_title="NYC acquisitions", layout="wide")
# A tile's comparison wraps onto a second line instead of being cut off.
st.html("<style>[data-testid='stMetricDelta'] * {white-space: normal !important;}</style>")

BOROUGH_ORDER = ["Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"]
ALL_TYPES = "All types"


# Cached for ten minutes: every viewer shares one answer.
@st.cache_data(ttl=600)
def load_years(category_ids: tuple[int, ...] | None = None):
    return metrics.price_per_sq_ft_by_year(db.get_engine(), category_ids=category_ids)


@st.cache_data(ttl=600)
def load_recovery(category_ids: tuple[int, ...] | None = None):
    boroughs = metrics.borough_recovery(db.get_engine(), category_ids=category_ids)
    return boroughs.set_index("borough_name").loc[BOROUGH_ORDER].reset_index()


@st.cache_data(ttl=600)
def load_boroughs():
    return metrics.boroughs(db.get_engine())


@st.cache_data(ttl=600)
def load_momentum(borough_id: int | None = None, category_ids: tuple[int, ...] | None = None):
    return metrics.neighborhood_change(db.get_engine(), borough_id=borough_id,
                                       category_ids=category_ids)


def borough_ids() -> dict[str, int]:
    """Each borough's database number, by name."""
    boroughs = load_boroughs()
    return dict(zip(boroughs["borough_name"], boroughs["borough_id"].astype(int).tolist()))


def chosen_borough_id(borough: str) -> int | None:
    """The database id of the borough picked in the sidebar; None for all."""
    return None if borough == ALL_BOROUGHS else borough_ids()[borough]


def property_type_filter() -> str:
    """The sidebar dropdown: all five property types, or one."""
    return st.sidebar.selectbox("Property type", [ALL_TYPES, *metrics.PROPERTY_TYPES])


def type_words(choice: str) -> tuple[str, str]:
    """How the captions name the chosen type: (which deals, which price).

    All types: deals over all five, price over buildings only (vacant land is
    priced per lot square foot). One type: that type for both.
    """
    if choice == ALL_TYPES:
        return ("all five property types",
                "building median price per square foot (vacant land left out)")
    if choice == "Vacant land":
        return ("vacant land only", "median price per lot square foot, vacant land only")
    return (f"{choice.lower()} only", f"median price per square foot, {choice.lower()} only")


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


def against(now: float, then: float, kind: str) -> str:
    """The two figures behind a percent change tile: "$380 against $373"."""
    text = f"{charts.fmt(now, kind)} against {charts.fmt(then, kind)}"
    # Two unescaped dollar signs would be read as markup and garble the tile.
    return text.replace("$", "\\$")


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


def money_text(value: float) -> str:
    """A price in a table: whole dollars, with cents under $10."""
    return charts.fmt(value, "money")


def borough_table(boroughs: pd.DataFrame, choice: str) -> None:
    """Question 5: each borough's 2026 beside its 2023, with the verdict."""
    unit = value_unit(choice)
    before, after = f"$/{unit} 2023", f"$/{unit} 2026"
    table = pd.DataFrame({
        "Borough": boroughs["borough_name"],
        "Deals 2023": boroughs["deals_2023"],
        "Deals 2026": boroughs["deals_2026"],
        "Deal change": boroughs["deals_change_pct"].map(signed_percent),
        before: boroughs["median_2023"].round(2),
        after: boroughs["median_2026"].round(2),
        "Price change": boroughs["price_change_pct"].map(signed_percent),
        "Verdict": boroughs["verdict"].str.capitalize(),
    })
    counts = st.column_config.NumberColumn(format="localized")
    # A Styler writes $1,234 on screen while the column stays a sortable number.
    money = {before: money_text, after: money_text}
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


def overview(boroughs: pd.DataFrame, then: pd.Series, now: pd.Series, choice: str) -> None:
    """The takeaway and headline numbers: 2026 against 2023."""
    deals_change = fraction_change(now["deals"], then["deals"])
    price_change = fraction_change(now["median_price_per_sq_ft"], then["median_price_per_sq_ft"])

    charts.takeaway(
        recovery_takeaway(boroughs),
        f"2026 against 2023, 1 January to 30 September. Deals count "
        f"{type_words(choice)[0]}; price is the {type_words(choice)[1]}.",
    )
    charts.kpi_row([
        {"label": "2026 deals", "value": now["deals"], "kind": "count",
         "delta": now["deals"] - then["deals"], "versus": "vs 2023"},
        {"label": "Deals vs 2023", "value": deals_change, "kind": "percent",
         "versus": against(now["deals"], then["deals"], "count")},
        {"label": f"2026 median price per {value_unit(choice)}", "value": now["median_price_per_sq_ft"],
         "kind": "money",
         "delta": now["median_price_per_sq_ft"] - then["median_price_per_sq_ft"],
         "versus": "vs 2023"},
        {"label": f"Price per {value_unit(choice)} vs 2023", "value": price_change, "kind": "percent",
         "versus": against(now["median_price_per_sq_ft"], then["median_price_per_sq_ft"],
                           "money")},
    ])


def verdict_section(boroughs: pd.DataFrame, choice: str) -> None:
    """Question 6: is the market back, borough by borough?"""
    recovered = int((boroughs["verdict"] == "recovered").sum())
    charts.headline(
        f"{recovered} of {len(boroughs)} boroughs have fully recovered",
        f"Recovery verdict, 2026 against 2023, 1 January to 30 September. Recovered: "
        f"deal count ({type_words(choice)[0]}) and {type_words(choice)[1]} both at or "
        "above 2023. Partly: one of the two. Not recovered: "
        f"neither. No verdict with fewer than {metrics.MIN_DEALS} deals, or priced deals, "
        "in either year.",
    )
    charts.verdict_row(
        [(b.borough_name, b.verdict.capitalize()) for b in boroughs.itertuples()]
    )


def trend_sections(years: pd.DataFrame, then: pd.Series, now: pd.Series, choice: str) -> None:
    """Question 4: deals and price for each year."""
    period = "1 January to 30 September of each year"
    charts.headline(
        f"Deals went from {then['deals']:,.0f} in 2023 to {now['deals']:,.0f} in 2026",
        f"Deal count, {type_words(choice)[0]}, {period}.",
    )
    charts.show(charts.trend_line(years, "year", "deals", kind="count"))
    charts.headline(
        f"Median price per {area_unit(choice)} went from {charts.fmt(then['median_price_per_sq_ft'], 'money')} "
        f"to {charts.fmt(now['median_price_per_sq_ft'], 'money')}",
        f"{type_words(choice)[1].capitalize()}, {period}.",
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


def borough_section(boroughs: pd.DataFrame, choice: str) -> None:
    """Question 5: each borough, 2026 against 2023."""
    charts.headline(
        borough_headline(boroughs),
        f"Each borough, 2026 against 2023, 1 January to 30 September. Deals count "
        f"{type_words(choice)[0]}; price is the {type_words(choice)[1]}.",
    )
    borough_table(boroughs, choice)


def market_recovery() -> None:
    """Screen 1: has the market bounced back since 2023?"""
    st.title("Market recovery")
    choice = property_type_filter()
    category_ids = None if choice == ALL_TYPES else metrics.PROPERTY_TYPES[choice]
    years = load_years(category_ids)
    by_year = years.set_index("year")
    then, now = by_year.loc[2023], by_year.loc[2026]
    boroughs = load_recovery(category_ids)

    overview(boroughs, then, now, choice)
    verdict_section(boroughs, choice)
    trend_sections(years, then, now, choice)
    borough_section(boroughs, choice)
    real_sale_note()


ALL_BOROUGHS = "All"
NOT_ENOUGH = metrics.NOT_ENOUGH_DEALS.capitalize()
NO_LABEL = "No label"
ALL_DIRECTIONS = "All"


def in_words(borough: str) -> str:
    """A borough as a sentence writes it: "the Bronx", "Queens"."""
    return "the Bronx" if borough == "Bronx" else borough


def area_unit(choice: str) -> str:
    """What a price is per: vacant land is priced on its lot (spec)."""
    return "lot square foot" if choice == "Vacant land" else "square foot"


def neighborhoods(count: int) -> str:
    return f"{count} neighborhood" if count == 1 else f"{count} neighborhoods"


def momentum_words(borough: str, choice: str) -> tuple[str, str]:
    """How the captions name the filters: (the period and scope, the measures)."""
    which, price = type_words(choice)
    types = "all property types" if choice == ALL_TYPES else which
    scope = "" if borough == ALL_BOROUGHS else f"{in_words(borough)} only, "
    return (f"2026 against 2025, 1 January to 30 September, {scope}{types}",
            f"Price is the {price}; deals count {which.removesuffix(' only')}.")


def momentum_overview(
    hoods: pd.DataFrame, borough: str, choice: str, period: str, measures: str
) -> None:
    """The takeaway and tiles: how many neighborhoods are heating and cooling."""
    heating = int((hoods["label"] == metrics.HEATING).sum())
    cooling = int((hoods["label"] == metrics.COOLING).sum())
    qualifying = int(hoods["qualifies"].sum())
    filters = []
    if choice != ALL_TYPES:
        filters.append(f"for {choice.lower()}")
    if borough != ALL_BOROUGHS:
        filters.append(f"in {in_words(borough)}")
    if qualifying:
        verb = "is" if heating == 1 else "are"
        answer = f"{neighborhoods(heating)} {verb} heating, {cooling} cooling"
    else:
        answer = "no neighborhood has enough deals to compare"
    sentence = f"{' '.join(filters)}, {answer}" if filters else answer
    charts.takeaway(
        sentence[0].upper() + sentence[1:],
        f"{period}. {measures} Heating: price and deals both up; "
        f"cooling: both down. Counted over the {qualifying} of {len(hoods)} neighborhoods "
        f"with at least {metrics.MIN_DEALS} deals, and {metrics.MIN_DEALS} priced deals, "
        "in both years.",
    )
    enough = f"of {qualifying} with enough deals"
    charts.kpi_row([
        {"label": "Heating", "value": heating, "kind": "count", "versus": enough},
        {"label": "Cooling", "value": cooling, "kind": "count", "versus": enough},
        {"label": "Neighborhoods with enough deals", "value": qualifying, "kind": "count",
         "versus": f"of {len(hoods)} with a deal"},
    ])


def change_extremes(heating: pd.DataFrame, cooling: pd.DataFrame) -> str:
    """Question 2's headline: the biggest rise and fall, where there is one."""
    parts = []
    if len(heating):
        top = heating.loc[heating["change"].idxmax()]
        parts.append(f"{top['neighborhood_name']} rose most, "
                     f"{signed_percent(top['price_change_pct'])}")
    if len(cooling):
        bottom = cooling.loc[cooling["change"].idxmin()]
        parts.append(f"{bottom['neighborhood_name']} fell most, "
                     f"{signed_percent(bottom['price_change_pct'])}")
    return "; ".join(parts) or "No neighborhood is heating or cooling"


def heating_cooling_section(hoods: pd.DataFrame, period: str, measures: str, unit: str) -> None:
    """Question 2: the top 10 heating and every cooling neighborhood, side by side."""
    bars = hoods.assign(change=hoods["price_change_pct"] / 100)  # a fraction for the % labels
    heating = bars[bars["label"] == metrics.HEATING]
    cooling = bars[bars["label"] == metrics.COOLING]
    judged = bool(hoods["qualifies"].any())
    charts.headline(
        change_extremes(heating, cooling) if judged
        else "No neighborhood has enough deals to compare",
        f"Change in median price per {unit}, {period}. {measures} "
        "Neighborhoods with mixed signals or no label appear only in the table below.",
    )
    left, right = st.columns(2)
    with left:
        st.markdown(f"**Heating: the top {min(10, len(heating))} of {len(heating)}**"
                    if judged else "**Heating**")
        if len(heating):
            charts.show(charts.ranked_bar(heating, "neighborhood_name", "change",
                                          kind="percent"))
        else:
            charts.nothing_to_show("heating neighborhoods")
    with right:
        st.markdown(f"**Cooling: all {len(cooling)}**" if judged else "**Cooling**")
        if len(cooling):
            charts.show(charts.ranked_bar(cooling, "neighborhood_name", "change",
                                          kind="percent", top=len(cooling), smallest=True))
        else:
            charts.nothing_to_show("cooling neighborhoods")


def change_text(value: float) -> str:
    """A change as this table writes it: "+64.2%", or "Not enough deals"."""
    return NOT_ENOUGH if pd.isna(value) else f"{value:+.1f}%"


def change_number(values: pd.Series) -> pd.Series:
    """Percent changes to one decimal as numbers; empty when too few deals."""
    return values.astype(float).map(lambda value: round(value, 1))


def direction_text(label: str | None, qualifies: bool) -> str:
    """The Direction cell: the label; "No label" when price or deals are flat;
    "Not enough deals" when there are too few to judge."""
    if label is not None and not pd.isna(label):
        return label.capitalize()
    return NO_LABEL if qualifies else NOT_ENOUGH


def neighborhood_table(
    hoods: pd.DataFrame, borough_names: dict[int, str], period: str, measures: str, unit: str
) -> None:
    """Questions 1 and 3: every neighborhood, its two changes, and its label."""
    mixed = hoods[hoods["label"] == metrics.PRICE_UP_DEALS_DOWN]
    sentence = f"{neighborhoods(len(mixed))} saw prices rise on falling deals"
    if not hoods["qualifies"].any():
        sentence = "No neighborhood has enough deals to judge its direction"
    if len(mixed):
        lead = mixed.loc[mixed["price_change_pct"].idxmax()]
        sentence += (f", led by {lead['neighborhood_name']} "
                     f"({signed_percent(lead['price_change_pct'])} price)")
    heading = st.container()  # the headline goes above the dropdown, written once it is read
    # Question 3: narrow this table (only) to one Direction label.
    labels = [metrics.HEATING, metrics.COOLING, metrics.DEALS_UP_PRICE_DOWN,
              metrics.PRICE_UP_DEALS_DOWN]
    choice = st.selectbox(
        "Direction", [ALL_DIRECTIONS, *(l.capitalize() for l in labels), NO_LABEL, NOT_ENOUGH]
    )
    shown = "all directions" if choice == ALL_DIRECTIONS else f"\"{choice}\""
    caption = (
        f"Every neighborhood with a deal in either year, {period}. "
        f"{measures} Listed by price change, largest rise first. "
        f"Deal change reads \"{NOT_ENOUGH}\" where either year has fewer than "
        f"{metrics.MIN_DEALS} deals. Price change and Direction also read it where "
        f"either year has fewer than {metrics.MIN_DEALS} with a price per {unit}. "
        f"Direction filter, this table only: {shown}."
    )
    with heading:
        charts.headline(sentence, caption)
    ordered = hoods.sort_values("price_change_pct", ascending=False, na_position="last")
    table = pd.DataFrame({
        "Neighborhood": ordered["neighborhood_name"],
        "Borough": ordered["borough_id"].map(borough_names),
        # Numbers, not text, so that sorting the table orders them by size.
        "Price change": change_number(ordered["price_change_pct"]),
        "Deal change": change_number(ordered["deals_change_pct"]),
        "Direction": [direction_text(label, ok)
                      for label, ok in zip(ordered["label"], ordered["qualifies"])],
    })
    if choice != ALL_DIRECTIONS:
        table = table[table["Direction"] == choice]
    if table.empty:
        charts.nothing_to_show("these filters" if choice == ALL_DIRECTIONS else f"\"{choice}\"")
    else:
        percent = st.column_config.NumberColumn(format="%+.1f%%")
        st.dataframe(
            table, hide_index=True, width="stretch", placeholder=NOT_ENOUGH,
            column_config={"Price change": percent, "Deal change": percent},
        )


def neighborhood_momentum() -> None:
    """Screen 2: which neighborhoods are heating up or cooling off?"""
    st.title("Neighborhood momentum")
    ids = borough_ids()
    borough = st.sidebar.selectbox("Borough", [ALL_BOROUGHS, *BOROUGH_ORDER])
    choice = property_type_filter()
    hoods = load_momentum(
        chosen_borough_id(borough),
        None if choice == ALL_TYPES else metrics.PROPERTY_TYPES[choice],
    )
    period, measures = momentum_words(borough, choice)
    unit = area_unit(choice)
    momentum_overview(hoods, borough, choice, period, measures)
    heating_cooling_section(hoods, period, measures, unit)
    names = {number: name for name, number in ids.items()}
    neighborhood_table(hoods, names, period, measures, unit)
    real_sale_note()


@st.cache_data(ttl=600)
def load_type_change(borough_id: int | None = None):
    return metrics.property_type_change(db.get_engine(), borough_id)


@st.cache_data(ttl=600)
def load_type_shares(year: int, compare_year: int | None):
    return metrics.property_type_shares(db.get_engine(), year, compare_year)


SHARE_YEAR = 2026
SHARE_BEFORE = 2025
SHARE_YEARS = [2023, 2024, 2025, 2026]
TYPE_PRICE = ("Price is each type's median price per square foot (vacant land per lot "
              "square foot); deals count that type only.")
NUMBER_WORDS = ["None", "One", "Two", "Three", "Four", "Five"]


def is_are(type_name: str) -> str:
    """"Vacant land is", but "Walk-ups are"."""
    return "is" if type_name == "Vacant land" else "are"


def focus_type(types: pd.DataFrame) -> str | None:
    """The type with the highest price change: accented on both charts, so a
    color means the same type across the screen. None if no type can be judged."""
    judged = types[types["price_change_pct"].notna()]
    if judged.empty:
        return None
    return judged.loc[judged["price_change_pct"].idxmax(), "property_type"]


def largest_share(shares: pd.DataFrame) -> pd.Series:
    """The property type with the most deals, for the tile and the pie headline."""
    return shares.loc[shares["share_pct"].idxmax()]


def type_period(borough: str) -> str:
    """The period and place behind the type changes, for captions."""
    place = "all boroughs" if borough == ALL_BOROUGHS else borough
    return f"2026 against 2025, 1 January to 30 September, {place}"


def mix_overview(types: pd.DataFrame, shares: pd.DataFrame, period: str, borough: str) -> None:
    """The takeaway and tiles: how many property types are gaining or losing steam."""
    heating = int((types["label"] == metrics.HEATING).sum())
    cooling = int((types["label"] == metrics.COOLING).sum())
    verb = "is" if heating <= 1 else "are"
    answer = (f"{NUMBER_WORDS[heating]} of {NUMBER_WORDS[len(types)].lower()} property types "
              f"{verb} heating")
    if not types["qualifies"].any():
        answer = "No property type has enough deals to compare"
    note = (f"{period}. {TYPE_PRICE} Heating (gaining steam): price and deals both up; "
            "cooling (losing steam): both down.")
    thin = list(types.loc[~types["qualifies"], "property_type"])
    if thin and types["qualifies"].any():
        note += f" Not enough deals to judge: {name_list(thin)}."
    charts.takeaway(answer, note)
    of_types = f"of {len(types)} property types"
    largest = largest_share(shares)
    # The share tile follows the pie, which always covers every borough.
    everywhere = "" if borough == ALL_BOROUGHS else "; all boroughs"
    charts.kpi_row([
        {"label": "Types gaining steam", "value": heating, "kind": "count", "versus": of_types},
        {"label": "Types losing steam", "value": cooling, "kind": "count", "versus": of_types},
        {"label": "Largest share", "value": largest["share_pct"] / 100, "kind": "percent",
         "versus": (f"{largest['property_type']}; {largest['compare_share_pct']:.1f}% "
                    f"in {SHARE_BEFORE}{everywhere}")},
    ])


def price_change_section(types: pd.DataFrame, period: str) -> None:
    """Questions 7 and 8: each type's price change, with its Direction label."""
    judged = types[types["price_change_pct"].notna()]
    missing = list(types.loc[types["price_change_pct"].isna(), "property_type"])
    if judged.empty:
        charts.headline("No property type has enough deals to compare",
                        f"Change in median price per square foot, {period}. {TYPE_PRICE}")
        charts.nothing_to_show()
    else:
        top = judged.loc[judged["price_change_pct"].idxmax()]
        name, change = top["property_type"], top["price_change_pct"]
        if change > 0:
            moved = "rose most in price"
        elif change < 0:
            moved = "fell least in price"
        else:
            moved = "held its price best"
        sentence = f"{name} {moved}, {signed_percent(change)}"
        if top["label"] == metrics.PRICE_UP_DEALS_DOWN:
            whose = "its" if name == "Vacant land" else "their"
            sentence += f", while {whose} deals fell {abs(top['deals_change_pct']):.1f}%"
        caption = (f"Change in median price per square foot, {period}. {TYPE_PRICE} "
                   "Compare vacant land's change, not its price, with the building types.")
        if missing:
            caption += f" Not on the bars, not enough deals: {name_list(missing)}."
        charts.headline(sentence, caption)
        bars = judged.assign(change=judged["price_change_pct"] / 100,  # a fraction for the % labels
                             direction=judged["label"].fillna(NO_LABEL.lower()))
        charts.show(charts.ranked_bar(bars, "property_type", "change", kind="percent",
                                      note="direction", highlight=focus_type(types)))


def type_table(types: pd.DataFrame) -> None:
    """Each type's prices, deal counts and Direction behind the bars."""
    ordered = types.sort_values("price_change_pct", ascending=False, na_position="last")
    table = pd.DataFrame({
        "Property type": ordered["property_type"],
        "$/sq ft 2025": ordered["median_2025"],
        "$/sq ft 2026": ordered["median_2026"],
        # Numbers, not text, so that sorting the table orders them by size.
        "Price change": change_number(ordered["price_change_pct"]),
        "Deals 2025": ordered["deals_2025"],
        "Deals 2026": ordered["deals_2026"],
        "Deal change": change_number(ordered["deals_change_pct"]),
        # Empty when too few deals, so the cell reads as the table's "Not enough deals".
        "Direction": [direction_text(label, ok) if ok else None
                      for label, ok in zip(ordered["label"], ordered["qualifies"])],
    })
    counts = st.column_config.NumberColumn(format="localized")
    money = {"$/sq ft 2025": money_text, "$/sq ft 2026": money_text}
    changes = ["Price change", "Deal change"]
    percent = st.column_config.NumberColumn(format="%+.1f%%")
    styled = (table.style.format(money, na_rep="–")
              .format("{:+.1f}%", subset=changes, na_rep=NOT_ENOUGH))
    st.dataframe(
        styled, hide_index=True, width="stretch", placeholder=NOT_ENOUGH,
        column_config={"Deals 2025": counts, "Deals 2026": counts,
                       **{column: percent for column in changes}},
    )


def points_words(change: float) -> str:
    """A change in share for a headline: "up 1.1 pts", "down 2.6 pts", "unchanged"."""
    rounded = round(change, 1)
    if rounded == 0:
        return "unchanged"
    return f"{'up' if rounded > 0 else 'down'} {abs(rounded):.1f} pts"


def share_choices() -> tuple[int, int | None]:
    """The pie's own dropdowns: the year shown and the year to compare with."""
    year = st.selectbox("Year", SHARE_YEARS, index=SHARE_YEARS.index(SHARE_YEAR))
    others = [None, *[y for y in SHARE_YEARS if y != year]]
    compare = st.selectbox("Compare with", others,
                           format_func=lambda y: "None" if y is None else str(y))
    return year, compare


def share_change_table(shares: pd.DataFrame, year: int, compare: int) -> None:
    """Each type's share in both years and the change in points, under the pie."""
    ordered = shares.sort_values("share_pct", ascending=False)
    before, now = f"Share {compare}", f"Share {year}"
    share = st.column_config.NumberColumn(format="%.1f%%")
    st.dataframe(
        pd.DataFrame({
            "Property type": ordered["property_type"],
            before: ordered["compare_share_pct"],
            now: ordered["share_pct"],
            "Change in points": ordered["share_change_points"],
        }),
        hide_index=True, width="stretch",
        column_config={
            before: share,
            now: share,
            "Change in points": st.column_config.NumberColumn(format="%+.1f pts"),
        },
    )


def deal_mix_section(focus: str | None) -> None:
    """Question 9: each type's share of the chosen year's deals, all boroughs."""
    heading = st.container()  # the headline goes above the dropdowns, written once they are read
    year, compare = share_choices()
    shares = load_type_shares(year, compare)
    largest = largest_share(shares)
    name = largest["property_type"]
    sentence = f"{name} {is_are(name)} {largest['share_pct']:.1f}% of {year} deals"
    if compare is not None:
        sentence += f", {points_words(largest['share_change_points'])} on {compare}"
    if focus is not None and focus != name:
        share = shares.set_index("property_type").loc[focus, "share_pct"]
        sentence += f"; {focus.lower()} {is_are(focus)} {share:.1f}%"
    caption = (f"Share of deals by property type, 1 January to 30 September {year}, "
               f"all boroughs: {shares['deals'].sum():,} deals across the five types.")
    slices = shares.assign(share=shares["share_pct"] / 100)  # a fraction for the % labels
    change = None
    if compare is not None:
        caption += f" Arrows show the change in share since {compare}, in percentage points."
        slices = slices.assign(change=slices["share_change_points"] / 100)
        change = "change"
    with heading:
        charts.headline(sentence, caption)
    charts.show(charts.share_pie(slices, "property_type", "share", change=change,
                                 highlight=focus))
    if compare is not None:
        share_change_table(shares, year, compare)


def property_mix() -> None:
    """Screen 3: which property types are buyers still paying up for?"""
    st.title("Property mix")
    borough = st.sidebar.selectbox("Borough", [ALL_BOROUGHS, *BOROUGH_ORDER])
    types = load_type_change(chosen_borough_id(borough))
    period = type_period(borough)
    # The Largest share tile always compares 2026 with 2025, whatever the pie shows.
    mix_overview(types, load_type_shares(SHARE_YEAR, SHARE_BEFORE), period, borough)
    price_change_section(types, period)
    type_table(types)  # the figures behind the bars, in the same section
    deal_mix_section(focus_type(types))
    real_sale_note()


VALUE_PERIOD = f"1 January to 30 September {metrics.BEST_VALUE_YEAR}"


@st.cache_data(ttl=600)
def load_value_ranking(borough_id: int, category_ids: tuple[int, ...]):
    return metrics.best_value_ranking(db.get_engine(), borough_id, category_ids)


@st.cache_data(ttl=600)
def load_gap(neighborhood_id: int, category_ids: tuple[int, ...]):
    return metrics.gap_vs_borough(db.get_engine(), neighborhood_id, category_ids).iloc[0]


@st.cache_data(ttl=600)
def load_neighborhood_years(neighborhood_id: int, category_ids: tuple[int, ...]):
    return metrics.neighborhood_price_by_year(db.get_engine(), neighborhood_id, category_ids)


def value_unit(choice: str) -> str:
    """The short area unit for labels: vacant land is priced on its lot (spec)."""
    return "lot sq ft" if choice == "Vacant land" else "sq ft"


def only_neighborhood(ranking: pd.DataFrame, unit: str) -> str:
    """The wording when one neighborhood qualifies: nothing was compared."""
    best = ranking.iloc[0]
    return (f"{best['neighborhood_name']} is the only neighborhood with at least "
            f"{metrics.MIN_DEALS} priced deals: "
            f"{charts.fmt(best['sq_ft_per_million'], 'count')} {unit} per $1 million")


def borough_count(gap: pd.Series, unit: str) -> str:
    """All the borough's deals, and how many of them the median rests on."""
    return (f"{int(gap['borough_deals']):,} deals, "
            f"{int(gap['borough_priced_deals']):,} with a price per {unit}")


def value_overview(borough: str, ranking: pd.DataFrame, gap: pd.Series, price: str,
                   unit: str) -> None:
    """The takeaway and tiles: the best buy, the borough median, the chosen gap."""
    best = ranking.iloc[0]
    best_space = charts.fmt(best["sq_ft_per_million"], "count")
    # The borough as a whole, by the same formula: 1,000,000 / its median.
    borough_space = charts.fmt(1_000_000 / gap["borough_median"], "count")
    if len(ranking) == 1:
        text = f"In {borough}, {only_neighborhood(ranking, unit)}"
    else:
        text = (f"In {borough}, {best['neighborhood_name']} buys the most space per "
                f"$1 million: {best_space} {unit}")
    charts.takeaway(
        text,
        f"{price.capitalize()}, {VALUE_PERIOD}. Neighborhoods with at least "
        f"{metrics.MIN_DEALS} priced deals.",
    )
    charts.kpi_row([
        {"label": f"Best {unit} per $1M", "value": best["sq_ft_per_million"], "kind": "count",
         "versus": f"{best['neighborhood_name']}, vs {borough_space} for {borough}"},
        {"label": f"Borough median $/{unit}", "value": gap["borough_median"], "kind": "money",
         "versus": (f"{borough}, {borough_count(gap, unit)}; "
                    f"{gap['neighborhood_name']} is "
                    f"{charts.fmt(gap['neighborhood_median'], 'money')}")},
        {"label": "Gap vs borough", "value": gap["gap_pct"] / 100, "kind": "percent",
         "versus": f"{gap['neighborhood_name']} (negative = cheaper)"},
    ])


def most_space_section(ranking: pd.DataFrame, borough: str, price: str, unit: str) -> None:
    """Question 10: every qualifying neighborhood, most space per $1 million first."""
    best, worst = ranking.iloc[0], ranking.iloc[-1]
    area = "Lot square feet" if unit == "lot sq ft" else "Square feet"
    if len(ranking) == 1:
        title = only_neighborhood(ranking, unit)
        which = f"The only neighborhood with at least {metrics.MIN_DEALS} priced deals."
    else:
        title = (f"{best['neighborhood_name']} gives "
                 f"{charts.fmt(best['sq_ft_per_million'], 'count')} {unit} per $1 million; "
                 f"{worst['neighborhood_name']} only "
                 f"{charts.fmt(worst['sq_ft_per_million'], 'count')}")
        which = (f"All {len(ranking)} neighborhoods with at least "
                 f"{metrics.MIN_DEALS} priced deals.")
    charts.headline(
        title,
        f"{area} per \\$1 million (1,000,000 / {price}), {borough}, {VALUE_PERIOD}. {which}",
    )
    charts.show(charts.ranked_bar(
        ranking, "neighborhood_name", "sq_ft_per_million", kind="count", top=len(ranking),
        detail="median_price_per_sq_ft", detail_words=f"Median price per {unit}",
    ))


def gap_section(gap: pd.Series, borough: str, price: str, unit: str) -> None:
    """Question 11: the chosen neighborhood against its borough."""
    pct = gap["gap_pct"]
    hood = gap["neighborhood_name"]
    if pd.isna(pct):
        charts.headline(
            f"{hood} has too few priced deals to compare with {borough}",
            f"Gap vs borough: {price}, {VALUE_PERIOD}.",
        )
        return
    side = "below" if pct < 0 else "above"
    hood_deals = f"{int(gap['priced_deals']):,} priced deals"
    borough_deals = borough_count(gap, unit)
    charts.headline(
        f"{hood} is {charts.fmt(abs(pct) / 100, 'percent')} {side} the {borough} median",
        f"Gap vs borough: {price}, {VALUE_PERIOD}; negative means cheaper "
        f"than the borough. {hood}: {hood_deals}; {borough}: {borough_deals}.",
    )
    charts.kpi_row([
        {"label": f"{hood} median $/{unit}", "value": gap["neighborhood_median"],
         "kind": "money", "versus": f"on {hood_deals}"},
        {"label": f"{borough} median $/{unit}", "value": gap["borough_median"],
         "kind": "money", "versus": f"on {borough_deals}"},
    ])


def years_title(years: pd.DataFrame, hood: str, unit: str) -> str:
    """The yearly headline. A rise or fall only when the first and last years
    each have at least 10 priced deals (AC-4, AC-22)."""
    first, last = years.iloc[0], years.iloc[-1]
    if pd.isna(last["median_price_per_sq_ft"]):
        return f"{hood}: not enough deals for a price per {unit} in {int(last['year'])}"
    latest = (f"{hood}: {charts.fmt(last['median_price_per_sq_ft'], 'money')} per {unit} "
              f"in {int(last['year'])}")
    if len(years) == 1:
        return latest
    if min(first["priced_deals"], last["priced_deals"]) < metrics.MIN_DEALS:
        return f"{latest}; not enough deals to compare with {int(first['year'])}"
    direction = "down" if last["median_price_per_sq_ft"] < first["median_price_per_sq_ft"] else "up"
    return (f"{latest}, {direction} from "
            f"{charts.fmt(first['median_price_per_sq_ft'], 'money')} in {int(first['year'])}")


def value_years_section(years: pd.DataFrame, hood: str, type_name: str, price: str,
                        unit: str) -> None:
    """Question 12: the chosen neighborhood's price per square foot, year by year."""
    if years.empty:
        charts.nothing_to_show(f"{hood}, {type_name}")
        return
    charts.headline(
        years_title(years, hood, unit),
        f"{price.capitalize()}, 1 January to 30 September of each year. A rise or fall "
        f"is stated only when both years have at least {metrics.MIN_DEALS} priced deals.",
    )
    charts.show(charts.trend_line(years, "year", "median_price_per_sq_ft"))
    median = f"Median $/{unit}"
    table = pd.DataFrame({
        "Year": years["year"].astype(int),
        "Deals": years["deals"].astype(int),
        "Priced deals": years["priced_deals"].astype(int),
        median: years["median_price_per_sq_ft"],
    })
    st.dataframe(table.style.format({"Deals": "{:,.0f}", "Priced deals": "{:,.0f}",
                                     median: money_text}, na_rep="–"),
                 hide_index=True, width="stretch",
                 column_config={"Year": st.column_config.NumberColumn(format="%d")})


def best_value() -> None:
    """Screen 4: where does the money go furthest? (questions 10-12)

    One property type at a time: buildings are priced per floor square foot
    and vacant land per lot square foot, so the two are never mixed here.
    """
    st.title("Best value")
    borough = st.sidebar.selectbox("Borough", BOROUGH_ORDER, index=BOROUGH_ORDER.index("Brooklyn"))
    choice = st.sidebar.selectbox("Property type", list(metrics.PROPERTY_TYPES))
    category_ids = metrics.PROPERTY_TYPES[choice]
    type_name, price = type_words(choice)
    borough_id = borough_ids()[borough]

    ranking = load_value_ranking(borough_id, category_ids)
    if ranking.empty:
        st.sidebar.selectbox("Neighborhood", [], disabled=True)
        charts.nothing_to_show(f"{borough}, {type_name}")
        real_sale_note()
        return
    hood = st.sidebar.selectbox("Neighborhood", list(ranking["neighborhood_name"]))
    hood_id = int(ranking.set_index("neighborhood_name").loc[hood, "neighborhood_id"])
    gap = load_gap(hood_id, category_ids)

    unit = value_unit(choice)
    value_overview(borough, ranking, gap, price, unit)
    most_space_section(ranking, borough, price, unit)
    gap_section(gap, borough, price, unit)
    value_years_section(load_neighborhood_years(hood_id, category_ids), hood, type_name, price,
                        unit)
    real_sale_note()


SCREENS = {
    "Market recovery": market_recovery,
    "Neighborhood momentum": neighborhood_momentum,
    "Property mix": property_mix,
    "Best value": best_value,
}
screen = SCREENS[st.sidebar.radio("Screen", list(SCREENS))]
try:
    screen()
except (exc.OperationalError, exc.TimeoutError):
    # AC-23: unreachable, busy or timed out. Other errors are bugs and still show.
    st.error("Couldn't load the data, please try again.")
