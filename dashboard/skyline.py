"""The New York skyline across the top of every screen (Make it yours)."""

import base64

import streamlit as st

from dashboard.charts import ACCENT, PAPER, STAMP, TEXT

COMPANY = "Cornerstone Property Group"
BUILDING = "#10173A"  # silhouette
OUTLINE = "#C9F6FF"  # the light edge around it
PINK = "#D6368B"


def skyline_svg() -> str:
    """The New York skyline, drawn here so no photo rights are involved."""
    W, H = 1200, 200
    ground = 180
    shapes = []

    def box(x, w, h):
        shapes.append(f"<rect x='{x}' y='{ground - h}' width='{w}' height='{h}'/>")

    def poly(*pts):
        shapes.append("<polygon points='" + " ".join(f"{x},{ground - h}" for x, h in pts) + "'/>")

    # Brooklyn Bridge: two towers with pointed arches, cables and deck.
    for x in (70, 230):
        shapes.append(f"<path d='M{x} {ground} V72 H{x+34} V{ground} H{x+28} V112 "
                      f"Q{x+25} 94 {x+22} 112 V{ground} H{x+12} V112 Q{x+9} 94 {x+6} 112 "
                      f"V{ground} Z'/>")
    cables = ("<path d='M0 150 Q45 125 87 74 Q167 215 247 74 Q290 125 335 150' fill='none' "
              f"stroke='{OUTLINE}' stroke-width='2.5'/>")
    hangers = "".join(f"<path d='M{x} {y} V160' stroke='{OUTLINE}' stroke-width='1'/>"
                      for x, y in [(30, 135), (55, 112), (125, 119), (147, 137), (167, 144),
                                   (187, 137), (209, 119), (280, 112), (305, 135)])
    shapes.append("<rect x='0' y='160' width='345' height='5'/>")
    # Lower Manhattan and One World Trade Center.
    box(350, 28, 70); box(381, 22, 96); box(406, 30, 58)
    poly((440, 0), (446, 135), (470, 135), (476, 0))
    box(457, 2.5, 172)
    box(480, 26, 88); box(509, 34, 62); box(546, 20, 104); box(570, 36, 48)
    # Empire State Building.
    box(612, 60, 60); box(620, 44, 100); box(628, 28, 128); box(636, 12, 142); box(641, 2.5, 172)
    box(676, 24, 74); box(704, 32, 92); box(740, 22, 55)
    # Chrysler Building: tiered crown and needle.
    box(768, 32, 105)
    poly((770, 105), (774, 120), (778, 120), (780, 133), (783, 143), (784, 168),
         (785, 143), (788, 133), (790, 120), (794, 120), (798, 105))
    box(804, 26, 68); box(833, 18, 118); box(854, 34, 80)
    # 432 Park Avenue and Midtown.
    box(893, 14, 155); box(912, 30, 66); box(946, 24, 90)
    poly((974, 0), (974, 100), (998, 118), (998, 0))
    box(1002, 36, 52); box(1042, 22, 78)
    # Low walk-ups with rooftop water towers, then warehouses.
    for x, w, h in [(1068, 30, 40), (1101, 28, 48), (1132, 34, 34), (1169, 31, 44)]:
        box(x, w, h)
    for x, h in [(1076, 40), (1140, 34)]:
        box(x + 2, 2, h + 10); box(x + 12, 2, h + 10); box(x, 16, 0)
        shapes.append(f"<rect x='{x}' y='{ground - h - 22}' width='16' height='13'/>")
        poly((x, h + 22), (x + 8, h + 30), (x + 16, h + 22))
    # Lit windows: (left edge, columns, height of the top row).
    windows = "".join(
        f"<rect x='{x + 7 * col}' y='{ground - h}' width='3' height='4'/>"
        for x, columns, top in [(355, 3, 60), (385, 2, 84), (451, 2, 100), (485, 3, 76),
                                (550, 2, 92), (630, 4, 112), (709, 4, 80), (773, 4, 92),
                                (837, 2, 104), (860, 4, 68), (897, 1, 140), (950, 3, 78),
                                (1047, 2, 66)]
        for col in range(columns) for h in range(top, 8, -14) if (col * 5 + h // 14) % 3)
    body = "".join(shapes)
    sky = ("<defs><linearGradient id='dusk' x1='0' y1='0' x2='0' y2='1'>"
           f"<stop offset='0' stop-color='{PAPER}'/><stop offset='0.55' stop-color='#3A1C63'/>"
           f"<stop offset='0.82' stop-color='{PINK}'/><stop offset='1' stop-color='{STAMP}'/>"
           "</linearGradient></defs>")
    # Drawn twice: first as a thick light edge, then filled over it, so only
    # the outer outline of the whole skyline shows.
    return (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>"
            f"{sky}<rect width='{W}' height='{H}' fill='url(#dusk)'/>"
            f"<g fill='{OUTLINE}' stroke='{OUTLINE}' stroke-width='4'>{body}</g>"
            f"<g fill='{BUILDING}'>{body}</g><g fill='{STAMP}'>{windows}</g>{cables}{hangers}"
            f"<rect y='{ground}' width='{W}' height='{H - ground}' fill='{BUILDING}'/>"
            f"<rect y='{ground}' width='{W}' height='3' fill='{ACCENT}'/></svg>")


NAME_STYLE = (
    "text-align:center;font-family:Georgia,serif;font-weight:900;"
    "font-size:clamp(26px,4vw,56px);letter-spacing:5px;text-transform:uppercase;"
    # Gold-to-pink letters, lifted off the page by a hard dark shadow and a sunset glow.
    f"background:linear-gradient(180deg,#FFFFFF 15%,#FFE08A 50%,{STAMP} 70%,#FF7AB8 95%);"
    "-webkit-background-clip:text;background-clip:text;color:transparent;"
    f"filter:drop-shadow(3px 3px 0 {BUILDING}) drop-shadow(0 0 10px {PINK}) "
    f"drop-shadow(0 0 22px {PINK});padding:6px 0 14px")


def header() -> None:
    """The company name, then the skyline."""
    data = base64.b64encode(skyline_svg().encode()).decode()
    st.html(
        f"<div style='{NAME_STYLE}'>{COMPANY}</div>"
        f"<img src='data:image/svg+xml;base64,{data}' alt='New York City skyline' "
        f"style='width:100%;display:block;border-radius:10px;border:2px solid {OUTLINE}'>")
