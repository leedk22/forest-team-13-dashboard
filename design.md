# Design

How the dashboard looks: each screen as drawn, and the style rules every
chart follows. `/dashkit:design` draws the screens from `spec.md`;
`/dashkit:review-dashboard` checks the finished app against this file. The rules live in code in `dashboard/charts.py` and
`.streamlit/config.toml`; change a rule here and there together. Once the
dashboard is finished, the team makes the look its own in Make it yours
(`/dashkit:make-it-yours`).

---

## Screens

| # | Question | Chart | Tiles / notes |
|---|---|---|---|
| 1 | Neighborhood change, 2026 vs 2025, in price and deals | Table, sortable, with Direction label | Screen 2 tiles: neighborhoods heating, cooling, and with enough deals |
| 2 | Heating or cooling neighborhoods | Two ranked bar charts of price change %: the top 10 heating, and every cooling neighborhood | Split into two charts by Gibson Kete during #19 |
| 3 | Price up on falling deals | Same table as question 1, filtered to that label | |
| 4 | Deals and median price per sq ft by year, 2023-2026 | Two line charts (deals; price) | Screen 1 tiles: 2026 deals and change vs 2023; 2026 median price per sq ft and change vs 2023 |
| 5 | Each borough, 2026 vs 2023 | Table with recovery verdict column | |
| 6 | Recovered, partly or not recovered | Five verdict tiles above the question 5 table | |
| 7 | Property type change in price and deals | Ranked bars of price change % | Screen 3 tiles: types gaining, types losing, largest share |
| 8 | Gaining or losing steam | Direction label on the question 7 bars | |
| 9 | Share of deals by type | Pie with labeled percentages; Year dropdown (2023-2026, default 2026); Compare with dropdown (None or another year) adds a change in points to each slice label and a change table | Year dropdown approved by the Spec Lead; breaks the no-pie rule on purpose |
| 10 | Most space per dollar | Ranked bars of sq ft per $1 million | Screen 4 tiles: best neighborhood's sq ft per $1 million, borough median price per sq ft, gap vs borough |
| 11 | Chosen neighborhood vs its borough | Headline with the gap %, tiles with the two medians | |
| 12 | Price per sq ft each year, chosen neighborhood | Line chart | |

Make it yours added three screens around these four. The sidebar order is
Cover, Proof trail, Market recovery (Exhibit A), Neighborhood momentum (B),
Property mix (C), Best value (D), Shortlist. The app opens on the cover, and
every screen sits under the New York skyline.

Every screen but the cover opens with a takeaway sentence computed from the data, then the
tiles, then one section per question. Each of them ends with the note "How we
count a real sale" (price of at least $10,000, whole buildings and land only,
one deal counted once) and the limit that the sales data cannot show rents or
returns. All periods are January to September.

### Cover (where the app opens)

```
CORNERSTONE PROPERTY GROUP   (above the skyline, every screen)
[ New York skyline, light outline, sunset sky ]
CASE FILE - 2027 ACQUISITIONS   (stamp)
The Evidence Room
Where to buy in 2027, with the proof behind every call.
Database: Cornerstone Property Group (cornerstone)
What's in the file: one line for each of the other six screens
What this file can't tell you: rents or returns
Exhibit 0: the stakeholder's email, word for word
```

### Proof trail

```
Takeaway: "N sale records come down to N real deals" (computed)
TILES  [Sale records] [Records removed or merged] [Real deals]
Section: ranked bars of records left after each step, all dates, with a
         table: Step | Records left | Why
Section: Challenge this verdict. Slider: smallest price that counts
         ($50,000, $100,000 default, $250,000, $500,000)
         headline "N of 5 borough verdicts hold at $X"
         table: Borough | Verdict at $10,000 | Verdict at $X | Result |
         Price change | Deal change
```

### Shortlist

```
SIDEBAR            MAIN
Property type      Takeaway: "N of N neighborhoods with enough deals are heating"
 [Walk-ups v]      TILES [With enough deals] [Heating] [Cooling]
                   Pin up to four (starts with the top three heating by price)
                   one card each: Direction, median $/sq ft and change,
                   deals and change, sq ft per $1 million
                   button: Download the committee case (text file)
                   note: a shortlist, not a buy recommendation
                   No qualifying neighborhood: says there is nothing to shortlist
```

### Screen 1: Market recovery

```
SIDEBAR            MAIN
Property type      Takeaway: "Manhattan and Brooklyn are back above 2023;
 [All types v]       the Bronx is not" (computed)
                   TILES
                   [2026 deals] [vs 2023] [2026 median $/sq ft] [vs 2023]

                   Section: Is the market back? (question 6)
                   [Manhattan] [Brooklyn] [Queens] [Bronx] [Staten Island]
                   five verdict tiles: recovered / partly / not recovered

                   Section: Deals by year (question 4)  - line chart
                   2023 ---- 2024 ---- 2025 ---- 2026   (deal count)

                   Section: Price by year (question 4)  - line chart
                   2023 ---- 2024 ---- 2025 ---- 2026   (median $/sq ft)

                   Section: Each borough, 2026 vs 2023 (question 5) - table
                   Borough | Deals 2023 | Deals 2026 | Change | $/sq ft 2023 |
                   $/sq ft 2026 | Change | Verdict
```

### Screen 2: Neighborhood momentum

```
SIDEBAR            MAIN
Borough            Takeaway: "N neighborhoods are heating, N cooling"
 [All v]           TILES
Property type      [Heating] [Cooling] [Neighborhoods with enough deals]
 [All types v]
                   Section: Who is heating, who is cooling (question 2)
                   two ranked bar charts of price change %, side by side
                   HEATING (top 10)             COOLING (all of them)
                   Upper West Side ### +64.2%   Bronx Hub ####  -9%
                   ...                          ...
                   Neighborhoods with mixed signals or no label appear
                   only in the table below.

                   Section: Every neighborhood (questions 1 and 3) - table
                   Neighborhood | Borough | Price change | Deal change | Direction
                   sortable; filter to "price up on falling deals" to answer
                   question 3. "Not enough deals" where fewer than 10.
```

### Screen 3: Property mix

```
SIDEBAR            MAIN
Borough            Takeaway: "Four of five property types are heating"
 [All v]           TILES
                   [Types gaining] [Types losing steam] [Largest share]

                   Section: What buyers pay up for (questions 7 and 8)
                   ranked bars of price change %, Direction label on each
                   Offices        ########## +11.9%  heating
                   ...
                   Vacant land    #######    +12.8%  price up on falling deals
                   table under the bars: Property type | $/sq ft 2025 |
                   $/sq ft 2026 | Price change | Deals 2025 | Deals 2026 |
                   Deal change | Direction (vacant land per lot square foot;
                   added by Noah Sanders, Design Lead, during #20)
                   Colors: the type with the highest price change is accented
                   on both the bars and the pie; the others are neutral on both
                   Largest share tile: compared with the same type's 2025 share

                   Section: Mix of deals (question 9)  - pie
                   Year [2026 v]  (dropdown on the pie only)
                   Compare with [None v]  (dropdown on the pie only)
                   pie of the five types, each slice labeled with its %,
                   plus "▲ 2.6 pts" / "▼ 1.1 pts" ("– 0.0 pts" if unchanged) when a year is compared
                   table: type | other year | this year | change in points
```

### Screen 4: Best value

```
SIDEBAR            MAIN
Borough            Takeaway: "In [borough], [neighborhood] buys the most
 [Brooklyn v]        space per $1 million"
Property type      TILES
 [Walk-ups v]      [Best sq ft per $1M] [Borough median $/sq ft] [Gap vs
Neighborhood         borough, chosen neighborhood]
 [Bushwick v]
                   Section: Most space per dollar (question 10)
                   ranked bars of sq ft per $1 million, neighborhoods with
                   at least 10 deals

                   Section: Chosen neighborhood vs its borough (question 11)
                   headline: gap % (negative = cheaper than the borough)
                   tiles: [Neighborhood median $/sq ft] [Borough median $/sq ft]

                   Vacant land reads "lot sq ft" wherever buildings read "sq ft".
                   One qualifying neighborhood: "[name] is the only neighborhood
                   with at least 10 priced deals", not a ranking.

                   Section: Price per sq ft by year (question 12) - line
                   2023 ---- 2024 ---- 2025 ---- 2026
                   table: Year | Deals | Priced deals | Median $/sq ft
                   A year with under 10 priced deals: "not enough deals" in
                   the headline, no rise or fall (AC-22)
```


---

## Make it yours

We made our dashboard **The Evidence Room** for Cornerstone Property Group,
because the committee will challenge every number, so every claim comes with its
proof. It opens on the case file with the stakeholder's own email, and our Proof
trail shows how 299,989 sale records become 9,732 real deals and lets the reader
test the borough verdicts under a stricter price rule. The Shortlist turns that
evidence into a buying case, while saying plainly that sales data can't show
rents or returns. We gave it a New York look, with an outlined skyline at
sunset, bold lettering on evening blue, and 🔥 and 🧊 marking what's heating up and
cooling off.

---

## Style rules

These are the house style. Until Make it yours, change a rule only for a
reason the stakeholder gives; in Make it yours the look is the team's to
change, with this file updated in the same commit.

### Page

- Each screen opens with one sentence stating the main takeaway, then a row
  of three or four headline numbers (`charts.kpi_row`), each shown against a
  comparison: last year, a target, or the average.
- Then one section per framed question, in the order the stakeholder's
  decision needs them.
- Filters sit in the sidebar and apply to the whole screen. Their defaults
  show the most recent complete period. Two filters sit beside the one thing
  they narrow instead: the Direction dropdown on Screen 2's table (question 3),
  named in that table's caption, and the Year and Compare with dropdowns on
  Screen 3's pie (question 9).
- The cover page, where the app opens, is the exception to the rules above:
  it shows the database's name and the stakeholder brief, word for word, and
  needs no takeaway, headline numbers, or filters. How it looks is the
  team's, from Make it yours.

### Choosing a chart

| The question compares | Chart | Helper |
|---|---|---|
| Items ranked by size | Horizontal bars, largest at the top | `charts.ranked_bar` |
| Change over time | A line | `charts.trend_line` |
| Shares of a whole (up to five parts) | Horizontal bars of percentages, not a pie | `charts.ranked_bar(kind="percent")` |
| Exact values someone will look up | A table | `st.dataframe` |
| Share of deals by property type for a chosen year (Screen 3, question 9 only) | Pie with labeled percentages and a Year dropdown | `charts.share_pie` |

Anything else (a distribution, two measures against each other): agree on
the chart with the team before building it, and add a row here.

### Words

- Every section's headline states its takeaway with the number, computed
  from the data: "The South earns 35% of sales", not "Sales by region"
  (`charts.headline`).
- Under the headline, one caption: the metric, its period, and its filters,
  as `spec.md` defines them.
- Labels in plain words, never column names: "Revenue", not
  `total_revenue`. Sentence case.

### Numbers

- Money in whole dollars ($1,234), with cents under $10 ($5.65); counts
  with separators (1,234); percentages to one decimal (12.3%).
- Bars start at zero.

### Color

- One accent color for what the headline is about; neutral gray for
  everything else; red only for a loss or a miss.
- A category keeps the same color on every chart.
- Color never carries a meaning alone: the headline or a label says it too.
- The look is New York at night: evening blue (#3D4C8C) background, electric cyan
  (#22D3EE) as the chart accent, periwinkle (#9AA5D1) the neutral, white text,
  serif headings. Gold (#FFC247) is for the case-file stamps and lit windows,
  pink (#D6368B) for the controls, the sunset and the glow around the company
  name; neither carries a meaning.
  On charts and number tiles, red still means only a loss or a miss (#FF9C9C).
- Lettering stands out (`charts.TEXT_STYLE`): gold (#FFE08A) screen titles,
  headline numbers and bold words, white headings with a dark shadow, captions
  at full strength, larger base text (17) and bold chart labels. The company
  name above the skyline is gold-to-pink with a shadow and glow.
- Heating carries a fire emoji and cooling an ice cube (`charts.flag`), on
  tiles, chart headings, bar labels, tables, the Direction filter and the
  shortlist; "gaining steam" and "losing steam" tiles too. The word always
  stays beside the emoji.
- The skyline header (`dashboard/skyline.py`, drawn by the team) is the one
  decoration. Charts stay plain: no 3-D, no background images, gridlines only
  where reading a value needs them.

### When there is nothing to show

- A filter that leaves no rows shows a short note (`charts.nothing_to_show`)
  in place of an error or an empty chart.
