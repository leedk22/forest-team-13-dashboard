"""Every headline, number tile, and chart on the dashboard, in one house style.

design.md states the style rules in words; this module is where they live in
code. Views call these helpers instead of drawing charts directly, so a view
built by any teammate, in any session, looks like the rest of the dashboard.
To change the look, change the rule in design.md and the matching line here
(and the theme in .streamlit/config.toml), never one view at a time.
In Make it yours the look is the team's to change: change it here and in
design.md in the same commit.

Number kinds: "money" ($1,234, or $5.65 under $10), "count" (1,234),
"percent" (12.3%, from a fraction such as 0.123).
"""

import html

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# The accent marks what the headline is about; everything else is neutral.
# Red is kept for a loss or a miss. The accent matches primaryColor in
# .streamlit/config.toml.
ACCENT = "#22D3EE"  # electric cyan
NEUTRAL = "#9AA5D1"
NEGATIVE = "#FF9C9C"
TEXT = "#FFFFFF"
PAPER = "#3D4C8C"  # evening blue
# The case-file stamps above each screen title. Never used on a chart.
STAMP = "#FFC247"  # gold

# d3 formats for chart labels, Python formats for headline numbers. Money
# under $10 keeps its cents: a $5.65 average order must not read as $6.
_D3 = {"money": "$,.0f", "count": ",.0f", "percent": ".1%", "cents": "$,.2f"}
_PY = {"money": "${:,.0f}", "count": "{:,.0f}", "percent": "{:.1%}", "cents": "${:,.2f}"}


def _kind(kind: str, largest: float) -> str:
    return "cents" if kind == "money" and abs(largest) < 10 else kind


def fmt(value, kind: str) -> str:
    """One number written the house way, for headlines and captions."""
    return _PY[_kind(kind, float(value))].format(float(value))


def _mixed_money(values, kind: str) -> bool:
    """Money on both sides of $10, so each label has to be written on its own."""
    return kind == "money" and values.abs().min() < 10 <= values.abs().max()


# Fire for heating, ice for cooling, always beside the word, never in place of it.
FIRE, ICE = "🔥", "🧊"


def flag(text):
    """A Direction label with its emoji: "Heating" gets fire, "Cooling" gets ice.
    Any other label, or none, comes back unchanged."""
    if not isinstance(text, str):
        return text
    mark = {"heating": FIRE, "cooling": ICE}.get(text.lower())
    return f"{mark} {text}" if mark else text


SHADOW = "#10173A"
BRIGHT = "#FFE08A"  # soft gold for screen titles and headline numbers

# Lettering that stands out: gold titles and numbers, white headings with a hard
# shadow, and captions at full strength. Added once, at the top of the app.
TEXT_STYLE = f"""<style>
h1, h1 span {{color:{BRIGHT} !important; font-weight:900 !important;
  text-shadow:3px 3px 0 {SHADOW}, 0 0 16px #D6368B;}}
h2, h3, h4 {{color:#FFFFFF !important; font-weight:800 !important;
  text-shadow:2px 2px 0 {SHADOW};}}
[data-testid='stMetricValue'] {{color:{BRIGHT}; font-weight:800; text-shadow:2px 2px 0 {SHADOW};}}
[data-testid='stMetricLabel'] p {{color:#FFFFFF; font-weight:700; font-size:1rem;}}
[data-testid='stMarkdownContainer'] p, [data-testid='stMarkdownContainer'] li
  {{text-shadow:1px 1px 0 {SHADOW};}}
[data-testid='stCaptionContainer'], [data-testid='stCaptionContainer'] p
  {{color:#FFFFFF !important; opacity:1 !important; font-size:0.95rem;}}
strong {{color:{BRIGHT};}}
</style>"""


def stamp(text: str) -> None:
    """The case-file label above a screen's title, such as "Exhibit A"."""
    st.html(
        f"<span style='display:inline-block;border:3px double {STAMP};color:{STAMP};"
        "padding:4px 14px;font-family:Courier New,monospace;font-weight:700;"
        f"letter-spacing:3px;text-transform:uppercase'>{html.escape(text)}</span>"
    )


def document(text: str) -> None:
    """A document shown word for word, on a sheet of the case file."""
    st.html(
        f"<div style='background:#4A5A9E;border:1px solid {NEUTRAL};border-top:8px solid "
        f"{ACCENT};padding:28px 36px;font-family:Georgia,serif;color:{TEXT};line-height:1.6;"
        f"white-space:pre-wrap'>{html.escape(text, quote=False)}</div>"
    )


def headline(takeaway: str, note: str = "") -> None:
    """A section's headline: the takeaway as a sentence, then what it measures.

    takeaway: the answer, with its number ("The South earns 35% of sales").
    note: the metric, its period, and its filters, from the spec.
    """
    st.subheader(takeaway.replace("$", "\\$"))
    if note:
        st.caption(note)


def takeaway(text: str, note: str = "") -> None:
    """The one sentence a screen opens with, then what it measures."""
    st.markdown("### " + text.replace("$", "\\$"))
    if note:
        st.caption(note)


def kpi_row(tiles: list[dict]) -> None:
    """A row of headline numbers, each against a comparison.

    Each tile is {"label", "value", "kind"} plus, optionally, "delta" (the
    change against the comparison, same kind, with cents when it or the value
    is under $10) and "versus" (what it is compared with, such as "vs last
    year"). A tile with "versus" but no "delta" shows the comparison in words,
    without an arrow ("of 40 with enough deals").
    """
    for column, tile in zip(st.columns(len(tiles)), tiles):
        if tile.get("delta") is None and tile.get("versus"):
            column.metric(tile["label"], fmt(tile["value"], tile["kind"]), tile["versus"],
                          delta_color="off", delta_arrow="off")
            continue
        delta = None
        if tile.get("delta") is not None:
            sign = "+" if float(tile["delta"]) >= 0 else "-"
            smaller = min(abs(float(tile["value"])), abs(float(tile["delta"])))
            precision = _kind(tile["kind"], smaller)
            delta = sign + _PY[precision].format(abs(float(tile["delta"])))
            if tile.get("versus"):
                delta += f" {tile['versus']}"
        # Red only for a loss; a gain or no change stays neutral gray.
        loss = delta is not None and delta.startswith("-")
        column.metric(
            tile["label"], fmt(tile["value"], tile["kind"]), delta,
            delta_color="normal" if loss else "off",
        )


def ranked_bar(
    df: pd.DataFrame,
    label: str,
    value: str,
    kind: str = "money",
    highlight: str | None = None,
    top: int = 10,
    smallest: bool = False,
    detail: str | None = None,
    detail_words: str = "",
    detail_kind: str = "money",
    note: str | None = None,
) -> go.Figure:
    """Items ranked by size: horizontal bars, largest at the top.

    The highlighted item (the largest, unless named) gets the accent color;
    the rest stay neutral. Each bar carries its value, so the chart needs no
    axis numbers or gridlines. smallest=True ranks falls instead: the most
    negative at the top, highlighted unless another item is named.
    detail names a second column shown on hover after detail_words, such as
    each neighborhood's price per square foot behind its bar.
    note names a column of words written on each bar after its value, such as
    a property type's Direction label; the values then carry their sign.
    """
    data = df.nsmallest(top, value) if smallest else df.nlargest(top, value)
    focus = highlight if highlight is not None else data.iloc[0][label]
    colors = [ACCENT if item == focus else NEUTRAL for item in data[label]]
    d3 = _D3[_kind(kind, data[value].abs().max())]
    fig = px.bar(data, x=value, y=label, orientation="h")
    fig.update_traces(
        marker_color=colors,
        texttemplate=f"%{{x:{d3}}}",
        textposition="outside",
        cliponaxis=False,
        hovertemplate=f"%{{y}}: %{{x:{d3}}}<extra></extra>",
    )
    if detail is not None:
        extra = _D3[_kind(detail_kind, data[detail].abs().max())]
        fig.update_traces(
            customdata=data[detail].to_numpy(),
            hovertemplate=(f"%{{y}}: %{{x:{d3}}}<br>{detail_words} "
                           f"%{{customdata:{extra}}}<extra></extra>"),
        )
    if note is not None:
        sign = "+" if kind == "percent" else ""
        fig.update_traces(text=data[note].tolist(),
                          texttemplate=f"%{{x:{sign}{d3}}}  %{{text}}")
    each_value = _mixed_money(data[value], kind) and note is None
    each_detail = detail is not None and _mixed_money(data[detail], detail_kind)
    if each_value or each_detail:
        shown = "%{text}" if each_value else f"%{{x:{d3}}}"
        if each_value:
            fig.update_traces(text=[fmt(v, kind) for v in data[value]], texttemplate=shown)
        hover = f"%{{y}}: {shown}"
        if each_detail:
            fig.update_traces(customdata=[fmt(v, detail_kind) for v in data[detail]])
            hover += f"<br>{detail_words} %{{customdata}}"
        elif detail is not None:
            hover += f"<br>{detail_words} %{{customdata:{extra}}}"
        fig.update_traces(hovertemplate=hover + "<extra></extra>")
    fig.update_yaxes(categoryorder="total descending" if smallest else "total ascending",
                     title=None)
    fig.update_xaxes(visible=False, rangemode="tozero")
    if (data[value] < 0).any():
        # Room left of the longest negative bar for its value label.
        fig.update_xaxes(range=[data[value].min() * 1.35, max(0, data[value].max()) * 1.1])
    if note is not None:
        # Room beyond the longest bar, on either side, for its value and words.
        low, high = min(0, data[value].min()), max(0, data[value].max())
        room = (high - low) * 0.9
        fig.update_xaxes(range=[low - room if low < 0 else 0, high + room if high > 0 else 0])
    return _house(fig, height=max(240, 34 * len(data) + 60))


def trend_line(df: pd.DataFrame, date: str, value: str, kind: str = "money") -> go.Figure:
    """Change over time: one line in the accent color, the latest value labeled."""
    data = df.sort_values(date)
    d3 = _D3[_kind(kind, data[value].abs().max())]
    fig = px.line(data, x=date, y=value)
    fig.update_traces(
        line={"color": ACCENT, "width": 3},
        hovertemplate=f"%{{x}}: %{{y:{d3}}}<extra></extra>",
    )
    if _mixed_money(data[value], kind):
        fig.update_traces(customdata=[fmt(v, kind) for v in data[value]],
                          hovertemplate="%{x}: %{customdata}<extra></extra>")
    last = data.iloc[-1]
    fig.add_annotation(
        x=last[date], y=last[value], text=fmt(last[value], kind),
        showarrow=False, xanchor="left", xshift=8, font={"color": ACCENT, "size": 14},
    )
    fig.update_xaxes(title=None, showgrid=False)
    if pd.api.types.is_integer_dtype(data[date]):
        fig.update_xaxes(dtick=1, tickformat="d")
    fig.update_yaxes(title=None, tickformat=d3, gridcolor="#5967A8")
    return _house(fig, height=320)


def points(change: float) -> str:
    """A change in share as arrow and points: "▲ 2.6 pts", "▼ 1.1 pts".

    A change that rounds to zero gets a neutral dash, not an arrow.
    """
    pts = round(change * 100, 1)
    if pts == 0:
        return "\u2013 0.0 pts"
    return f"{'▲' if pts > 0 else '▼'} {abs(pts):.1f} pts"


def share_pie(
    df: pd.DataFrame, label: str, value: str, change: str | None = None,
    highlight: str | None = None,
) -> go.Figure:
    """Shares of a whole as a pie, every slice labeled with its percentage.

    A deliberate exception to the no-pie rule (design.md, "Choosing a chart"),
    used only for the share of deals by property type. value holds fractions
    that add to 1 (0.123 is 12.3%). The largest slice gets the accent color;
    the rest step through neutrals. change, if given, names a column of share
    changes in fractions (0.026 is 2.6 points); each slice label then adds
    "▲ 2.6 pts", "▼ 1.1 pts" or, when unchanged, "– 0.0 pts".
    highlight names the slice to accent so it matches another chart on the
    screen; every other slice is then the same neutral as that chart's bars.
    """
    data = df.sort_values(value, ascending=False).reset_index(drop=True)
    names = data[label]
    if change is not None:
        names = [
            f"{n} ({points(c)})"
            for n, c in zip(data[label], data[change])
        ]
    greys = ["#D3D9F2", "#B5BEE4", "#9AA5D1", "#828EBE", "#6E7AAB"]
    colors = [ACCENT] + [greys[min(i, len(greys) - 1)] for i in range(len(data) - 1)]
    if highlight is not None:
        colors = [ACCENT if n == highlight else NEUTRAL for n in data[label]]
    fig = go.Figure(
        go.Pie(
            labels=names,
            values=data[value],
            sort=False,
            marker={"colors": colors, "line": {"color": PAPER, "width": 2}},
            texttemplate="%{label}<br>%{percent:.1%}",
            textposition="outside",
            hovertemplate="%{label}: %{percent:.1%}<extra></extra>",
        )
    )
    return _house(fig, height=360)


def verdict_row(items: list[tuple[str, str]]) -> None:
    """A row of word tiles: (label, verdict), such as ("Queens", "Recovered")."""
    for column, (name, verdict) in zip(st.columns(len(items)), items):
        column.metric(name, verdict)


def show(fig: go.Figure) -> None:
    """Put a chart on the page, full width, without the toolbar."""
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def nothing_to_show(what: str = "these filters") -> None:
    """The note shown when a filter leaves no rows."""
    st.info(f"No data for {what}. Widen the filters to see results.")


def _house(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={"l": 0, "r": 60, "t": 10, "b": 0},
        plot_bgcolor=PAPER,
        paper_bgcolor=PAPER,
        font={"color": TEXT, "size": 16, "weight": "bold"},
        showlegend=False,
    )
    return fig
