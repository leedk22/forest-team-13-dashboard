"""The New York skyline across the top of every screen (Make it yours)."""

import base64

import streamlit as st

from dashboard.charts import ACCENT, PAPER, STAMP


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
              f"stroke='{ACCENT}' stroke-width='2.5'/>")
    hangers = "".join(f"<path d='M{x} {y} V160' stroke='{ACCENT}' stroke-width='1'/>"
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
    return (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>"
            f"<rect width='{W}' height='{H}' fill='{PAPER}'/><g fill='{ACCENT}'>" + "".join(shapes)
            + f"</g>{cables}{hangers}<rect y='{ground}' width='{W}' height='4' fill='{STAMP}'/></svg>")


def header() -> None:
    data = base64.b64encode(skyline_svg().encode()).decode()
    st.html(f"<img src='data:image/svg+xml;base64,{data}' alt='New York City skyline' "
            "style='width:100%;display:block'>")
