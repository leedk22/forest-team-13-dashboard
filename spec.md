# Spec: NYC acquisitions dashboard

Source: `briefs/stakeholder-email.md`. Database: `cornerstone`.

## Stakeholder and decision

**Reader:** the Head of Acquisitions (name not given in the brief), who uses
the dashboard on their own before the January investment committee.

**Decision:** where to buy in 2027: which parts of the five boroughs and which
property types get the acquisition budget. The dashboard gives them a case
built on sales numbers, so the committee is not left with broker pitches and a
gut feeling.

## Framed questions

Every year is compared on January to September, because the data ends on
30 Sep 2026.

**Brief question A: which neighborhoods are heating up and which are cooling
off?**

1. For each neighborhood, how did the median price per square foot and the
   number of closed deals in January-September 2026 change compared with
   January-September 2025?
2. Which neighborhoods are heating (price and deals both up) and which are
   cooling (both down), counting only neighborhoods with at least 10 deals, and
   at least 10 with a price per square foot, in each period?
3. Which neighborhoods show a price rise on falling deal counts?

**Brief question B: has NYC real estate actually bounced back since 2023?**

4. For each year 2023-2026 (January-September only), how many deals closed,
   and what was the median price per square foot (buildings only), across
   the five property types?
5. By borough, how do deal count and median price per square foot in
   January-September 2026 compare with January-September 2023?
6. For each of the five boroughs, is the 2026 level above or below 2023 on
   both measures? Verdict per borough: recovered (both at or above 2023),
   partly (one), or not recovered (neither).

**Brief question C: which property types are buyers still paying up for, and
which are quietly losing steam?**

7. For each of the five property types, how did median price per square foot
   and deal count in January-September 2026 change compared with
   January-September 2025? (Vacant land uses price per lot square foot.)
8. Which property types are gaining (price and deals both up) and which are
   losing steam (both down)?
9. For January-September of each year 2023-2026, what share of all deals does
   each property type account for?

**Brief question D: once we narrow down a location, where do our dollars go
the furthest?**

10. Within a chosen borough and property type, which neighborhoods give the
    most space per dollar (square feet per $1 million), counting only
    neighborhoods with at least 10 deals with a price per square foot in
    January-September 2026?
11. For a chosen neighborhood, how does its price per square foot compare
    with the median of its borough, for the same property type?
12. For a chosen neighborhood and property type, how has price per square
    foot moved each year since 2023?

For multi-property deals, space is the total across every property in the deal.

## Metric definitions

| Metric | Formula | Granularity | Filters | Source |
|---|---|---|---|---|
| Deal | One group of sale rows with the same sale date, sale price and borough. Assigned to the neighborhood and property type of its first property, the row with the lowest `sale_id`. | One row per deal | `sale_price >= 10000`; `category_id` in 5, 7, 8, 14, 18, 25, 26; address has no comma (a comma marks a unit sale) | `sale`: `sale_date`, `sale_price`, `borough_id`, `neighborhood_id`, `category_id`, `address` |
| Price per square foot (deal) | Deal price / sum of `gross_sq_ft` across the deal's rows; for vacant land (categories 5, 26) / sum of `land_sq_ft`, labeled per lot square foot. A row with an area of 0 or no area counts as missing (the database stores missing area as 0). A deal with any row missing its area is left out of this metric only. | One row per deal | Deals as defined above | `sale`: `sale_price`, `gross_sq_ft`, `land_sq_ft` |
| Deal count (period) | Number of deals with a sale date in the period. | One row per group (neighborhood, borough or property type) per period | Period = 1 Jan to 30 Sep of a year | Deals |
| Median price per square foot (period) | Median of the deals' price per square foot in the period. When the group spans property types, buildings only (category_id 7, 8, 14, 18, 25): vacant land is priced per lot square foot, a different measure, so it joins only when the property type filter is vacant land. | One row per group per period | Same period; deals with an area only | Price per square foot (deal) |
| Change (%) | (this period - comparison period) / comparison period, for deal count and for median price per square foot. Comparison period = same 1 Jan-30 Sep window one year earlier, or 2023 for the recovery questions. Shown as "not enough deals" unless both periods have at least 10 deals; for price, at least 10 deals that have a price per square foot (buildings with a recorded area). | One row per group | Both periods >= 10 deals (price: >= 10 deals with a price per square foot) | Deal count (period); Median price per square foot (period) |
| Direction | From the two Change (%) figures: heating (price up, deals up); cooling (price down, deals down); price up on falling deals; deals up on falling price; no label if either change is "not enough deals" or exactly zero. Used for neighborhoods and property types. | One row per group | Both periods >= 10 deals (price: >= 10 deals with a price per square foot) | Change (%) |
| Recovery verdict | Per borough, 2026 vs 2023 (1 Jan-30 Sep): recovered (deal count, all five property types, and building median price per square foot both at or above 2023); partly (one); not recovered (neither). "Not enough deals" if either period has fewer than 10 deals (price: fewer than 10 with a price per square foot). With a property type chosen on Screen 1, the verdict uses only that type's deals and its median (vacant land per lot square foot). | One row per borough | All five property types together, or the one chosen | Change (%) |
| Share of deals | Property type's deal count / deal count of all five types, for 1 Jan-30 Sep of a year, as a percentage. Types: walk-ups (category_id 7, 14), elevator buildings (8), offices (18), warehouses (25), vacant land (5, 26). Shares for a year sum to 100%. | One row per property type per year | Deals as defined above | Deal count (period) |
| Change in share (points) | Share of deals in the chosen year minus share of deals in the comparison year, same property type, in percentage points (walk-ups: 57.8% in 2026 minus 56.7% in 2025 is +1.1 points). Shown only when a comparison year is chosen. | One row per property type | Both years 1 Jan-30 Sep; deals as defined above | Share of deals |
| Square feet per $1 million | 1,000,000 / median price per square foot, for a neighborhood, property type and period. For vacant land, lot square feet. Only groups with at least 10 deals that have a price per square foot in the period are ranked. | One row per neighborhood and property type | Period = 1 Jan-30 Sep; >= 10 deals with a price per square foot | Median price per square foot (period) |
| Gap vs borough (%) | (neighborhood median price per square foot - borough median price per square foot) / borough median, same property type and period. Negative = cheaper than the borough. | One row per neighborhood and property type | Period = 1 Jan-30 Sep; neighborhood >= 10 deals with a price per square foot | Median price per square foot (period) |

### How a real sale is decided

These rules sit behind the Deal metric above. Checked against the `cornerstone` database (299,989 rows, 1 Jan 2023 to
30 Sep 2026; one row per property sold).

- **Price test.** A real sale has `sale_price >= 10,000`. About a third of
  rows are $0 (101,316), and 6,153 more are under $10,000 (3,670 are exactly
  $10, 912 are $1). The database has no transfer flag, so price is the only
  test. Only 2,623 sales fall between $10,000 and $100,000, so the cutoff
  affects few rows.
- **Whole buildings and land only.** Include only these building categories
  (`building_class_category`), which leaves condo and co-op sales out:

  | Property type | Categories | Real sales |
  |---|---|---|
  | Walk-ups | 07 Rentals - Walkup; 14 Rentals - 4-10 Unit | 5,425; 1,221 |
  | Elevator buildings | 08 Rentals - Elevator | 1,248 |
  | Offices | 21 Office Buildings | 887 |
  | Warehouses | 30 Warehouses | 595 |
  | Vacant land | 05 Tax Class 1 Vacant Land; 31 Commercial Vacant Land | 2,021; 647 |

- **No unit sales.** A sale whose address contains a comma (for example
  "1739 LACOMBE AVENUE, 4B") is one apartment or floor sold out of a larger
  building, carrying the whole building's area. These are left out like condo
  and co-op sales: 1,075 of the 12,044 sales that otherwise pass, with a median
  price of $9 per square foot against $403 for the rest. The apartment-number
  column is empty for these rows, so the comma is the only signal; the Data
  Lead should confirm the pattern.
- **One deal, counted once.** A multi-property deal appears as several rows
  that each carry the full deal price. Among the rows that pass the two tests
  above, rows with the same sale date, sale price and borough are one deal.
  Group only these rows: a condo or co-op unit that happens to sell at the
  same price on the same day is not part of the deal. There are 2,002 such
  rows in 765 multi-row deals; 10,969 rows make 9,732 deals in all. For
  example, two Manhattan buildings sold together for $75,000,000 on 17 Jun
  2026. Counts use deals, not rows.
- **Price per square foot.** For a deal, the deal price divided by the sum of
  `gross_sq_ft` across all its rows. Vacant land has no building area, so land
  uses `land_sq_ft` (lot area) and is labeled that way. A row with an area of 0
  or no area is missing: its deal is left out of price-per-square-foot only, not
  out of counts.
- These rules are stated on screen.

### Open items and risks

Confirmed by the Data Lead against the `cornerstone` database:

- **Same-date, same-price, same-borough rule.** Of the 765 multi-row deals, 701
  sit in one neighborhood and 64 (8%) span neighboring neighborhoods, with
  matching odd prices that point to real portfolio deals. A deal is assigned to
  the neighborhood and property type of its first property, the row with the
  lowest `sale_id`, so every figure has one repeatable answer.
- **$10,000 cutoff.** Median price per square foot is $0.19 for sales of
  $1,000-$10,000, $4.63 for $10,000-$50,000 and about $410 above $250,000. The
  cutoff removes the nominal transfers; raising it to $100,000 would drop only
  294 of 9,732 deals. About 300 deals between $10,000 and $100,000 still look
  nominal, a known limit.
- **10-deal minimum.** Neighborhoods qualifying for Screen 2 at 5, 8, 10, 15
  and 20 deals: 84, 56, about 41, 28 and 16. Ten keeps a useful list without
  thin neighborhoods.
- **Comma means a unit sale.** Comma rows have a median of $8.78 per square
  foot against about $410 for the rest, and units in one tower carry the same
  whole-building area. A few comma rows may be real buildings; the rule can drop
  a small number of real deals.

Settled: AC-12's earlier counts (40 qualifying; 19 heating, 7 cooling, 8, 5,
1) did not follow the definitions above. Recomputed independently by the Data
Lead and the Spec Lead under the lowest-`sale_id` rule, they are 41; 18, 6, 8,
6, 3, and AC-12 and AC-13 now use these figures (approved by the Spec Lead,
Bennett Sturgill). Mott Haven/Port Morris qualifies with exactly 10 priced
deals in 2026, so it is the first to drop out if the data shifts.

Settled during #15: AC-12 drops from 41 to 40 qualifying neighborhoods, and
from 3 to 2 with no label (approved by the Spec Lead, Bennett Sturgill). The 41
was counted before the rule that an area of 0 counts as missing. Fort Greene's
$16,000,000 deal of 21 Aug 2026 is a walk-up (25,032 sq ft) sold with a vacant
lot whose floor area is 0, so under that rule the deal has no price per square
foot, Fort Greene has 9 priced deals in 2026, and it no longer qualifies.

Open item for the Data Lead: a vacant lot sold with a building has no floor
area by nature, so its 0 is not really missing. Pricing such deals on the
building's area alone would bring Fort Greene back (41) but would also move
AC-5 and the #13 and #14 figures. Kept as is for now.

Settled during #17: AC-18, AC-19 and AC-20 were counted on 30 Nov, before the
first property was fixed as the lowest `sale_id` and before an area of 0
counted as missing. Recounted under those rules (approved by the Spec Lead,
Bennett Sturgill): Crown Heights walk-ups are $247.87 per square foot in 2026
(4,034 square feet per $1 million, still first of 20), the gap is -39.2%
(was -39.9%), and 2023 and 2024 are $333.24 on 36 deals and $229.81 on 26
(were $339.09 on 35 and $231.11 on 25). Carroll Gardens, the Brooklyn median
and 2025 are unchanged.

## Data sources

All from the `cornerstone` database, confirmed by a read-only query that joins
the four tables below.

| Table | Columns used | Used for |
|---|---|---|
| `sale` | `sale_date`, `sale_price`, `borough_id`, `neighborhood_id`, `category_id`, `gross_sq_ft`, `land_sq_ft`, `address` | Every metric: deals, price per square foot, counts; `address` only to spot unit sales |
| `borough` | `borough_id`, `borough_name` | Borough names and the recovery verdict |
| `neighborhood` | `neighborhood_id`, `borough_id`, `neighborhood_name` | Neighborhood names and filters |
| `building_class_category` | `category_id`, `category_name` | The five property types |

Not used: `tax_class`, `meta.about`, and the `sale` columns for block, lot,
units, year built, zip code and apartment number (empty for in-scope rows).

## Screens and interactions

Four screens, in the order the stakeholder reads them. Filters are dropdowns
that pass a value to the query; there is no free-text box. Year is not a
filter, except for the share-of-deals pie on Screen 3 (question 9): every
comparison is January-September across years, so periods are always the same
length. The Spec Lead approved the Year dropdown on that pie (default 2026) and a Compare with dropdown that shows each type's change in share against another year, in percentage points.

Every screen carries a short "How we count a real sale" note (price of at
least $10,000, whole buildings and land only, one deal counted once) and the
limit that the sales data cannot show rents or returns.

| Screen | Answers questions | Shows | Filters |
|---|---|---|---|
| 1. Market recovery | 4, 5, 6 | Deal count and median price per square foot for each year 2023-2026 (Jan-Sep); recovery verdict per borough | Property type (all five, or one; the verdict follows the choice) |
| 2. Neighborhood momentum | 1, 2, 3 | Change (%) in median price per square foot and deal count, and the Direction label, for each neighborhood | Borough, property type |
| 3. Property mix | 7, 8, 9 | Change (%) and Direction for each of the five property types; share of deals for the chosen year (pie) | Borough; on the pie only: Year (2023-2026, default 2026) and Compare with (None or another year, default None) |
| 4. Best value | 10, 11, 12 | Square feet per $1 million by neighborhood; Gap vs borough; median price per square foot by year for a chosen neighborhood and type | Borough, property type, neighborhood |

## Acceptance criteria

Numbered once, in one sequence, and never renumbered. Tests are named after
them (`test_ac3_...`).

**Rules for every screen**

- **AC-1** (questions 1-12): Given the `sale` table, when deals are built, then
  only sales of $10,000 or more in category_id 5, 7, 8, 14, 18, 25, 26 appear:
  10,969 rows grouped into 9,732 deals, none with a comma in the address.
- **AC-2** (questions 1-12): Given the two Manhattan buildings sold together on
  17 Jun 2026 for $75,000,000, when deals are counted, then they count as 1
  deal with 143,101 square feet in total.
- **AC-3** (questions 1-12): Given any year comparison, when figures are shown,
  then every year covers 1 Jan to 30 Sep only (1,832 deals in 2023, 1,855 in
  2024, 1,979 in 2025, 2,131 in 2026).
- **AC-4** (questions 1-12): Given a group with fewer than 10 deals in either
  period, or fewer than 10 deals with a price per square foot when the change
  is in price, when a change is shown, then it reads "not enough deals" and
  has no direction label.
- **AC-5** (questions 1-12): Given the 58 deals where a property has an area of 0 or no area, when
  price per square foot is calculated, then they are left out of it but still
  counted as deals.
- **AC-6** (questions 1-12): Given any screen, when it loads, then it shows the
  "How we count a real sale" note and says the data cannot show rents or
  returns.

**Screen 1: Market recovery**

- **AC-7** (question 4): Given the Market recovery screen with all property
  types, when yearly figures show, then deal counts are 1,832 / 1,855 / 1,979
  / 2,131 and the building median price per square foot is $373.33 / $367.06
  / $364.27 / $380.00 for 2023 / 2024 / 2025 / 2026.
- **AC-8** (question 5): Given Brooklyn, when 2026 is compared with 2023, then
  deals go from 707 to 823 and the building median price per square foot from
  $436 to $407.
- **AC-9** (question 6): Given the five boroughs, when the recovery verdict
  shows, then Manhattan and Queens read "recovered" and the Bronx, Brooklyn
  and Staten Island read "partly". No borough reads "not recovered".

**Rule for every screen (continued)**

- **AC-10** (questions 1-12): Given the 1,075 sales with a comma in the
  address, when deals are built, then none of them appears in any figure.

**Screen 2: Neighborhood momentum**

- **AC-11** (question 1): Given Upper West Side (59-79), when January-September
  2026 is compared with 2025, then the median price per square foot goes from
  $566.56 to $930.17 (+64.2%) and deals from 10 to 17 (+70.0%).
- **AC-12** (question 2): Given all neighborhoods, when labels are applied,
  then 40 neighborhoods qualify (at least 10 deals, and at least 10 with a
  price per square foot, in both periods): 18 heating, 6 cooling, 8 deals up
  on falling price, 6 price up on falling deals, 2 with no label (Midtown
  West and Morrisania/Longwood, where deals are flat).
- **AC-13** (question 3): Given those 40, when "price up on falling deals" is
  shown, then it lists Ridgewood (+32.2% price, -7.5% deals), Astoria (+21.0%,
  -22.2%), Greenpoint (+20.9%, -26.3%), Sunset Park (+12.5%, -16.1%), Bedford
  Stuyvesant (+4.2%, -14.3%) and Mott Haven/Port Morris (+4.2%, -23.5%).
- **AC-14** (question 2): Given Midtown West, where deals are 13 in both years,
  when its label is set, then it shows no label.

**Screen 3: Property mix**

- **AC-15** (question 7): Given all boroughs, when January-September 2026 is
  compared with 2025, then median price per square foot and deals are:
  walk-ups $359.60 to $375.12 (+4.3%) and 1,122 to 1,232 (+9.8%); elevator
  buildings $152.78 to $162.48 (+6.3%) and 142 to 190 (+33.8%); offices
  $443.31 to $496.09 (+11.9%) and 165 to 184 (+11.5%); warehouses $443.83 to
  $476.98 (+7.5%) and 86 to 132 (+53.5%); vacant land $226.91 to $255.88 per
  lot square foot (+12.8%) and 464 to 393 (-15.3%).
- **AC-16** (question 8): Given those figures, when directions are shown, then
  walk-ups, elevator buildings, offices and warehouses read "heating" and
  vacant land reads "price up on falling deals".
- **AC-17** (question 9): Given January-September of each year, when shares
  are shown, then walk-ups are 59.5% / 54.9% / 56.7% / 57.8%, vacant land
  22.4% / 25.8% / 23.4% / 18.4% and elevator buildings 5.0% / 6.4% / 7.2% /
  8.9% for 2023 / 2024 / 2025 / 2026, and each year's five shares add up to
  100% (to the nearest 0.1%).

**Screen 4: Best value**

- **AC-18** (question 10): Given Brooklyn and walk-ups for January-September
  2026, when neighborhoods are ranked by square feet per $1 million, then 20
  neighborhoods qualify, Crown Heights is first at 4,034 square feet
  ($247.87 per square foot) and Carroll Gardens is last at 804 ($1,243.37).
- **AC-19** (question 11): Given Crown Heights walk-ups, when compared with the
  Brooklyn walk-up median of $407.42 (578 deals), then the gap is -39.2%.
- **AC-20** (question 12): Given Crown Heights walk-ups, when yearly figures
  show, then the median price per square foot is $333.24 / $229.81 / $313.95
  / $247.87 for 2023 / 2024 / 2025 / 2026, on 36 / 26 / 29 / 38 deals.

**Screen 1: Market recovery, filtered by property type**

- **AC-21** (question 6): Given Brooklyn with the property type set to
  walk-ups, when 2026 is compared with 2023, then deals go from 505 to 578 and
  the median price per square foot from $430.56 to $407.42, and the verdict
  reads "partly".

**Screen 4: Best value, thin years** (approved by the Spec Lead, Bennett
Sturgill, under #44)

- **AC-22** (question 12): Given a neighborhood and property type whose first
  or last year shown has fewer than 10 deals with a price per square foot
  (Fordham walk-ups: 3 in 2023), when the yearly headline shows, then it gives
  the latest year's median and reads "not enough deals" with no "up" or
  "down". The line and the yearly table still show every year, and the table
  has a "Priced deals" column beside "Deals" (Crown Heights walk-ups 2026: 38
  deals, 37 priced).

**Every screen: database failure** (approved by the Spec Lead, Bennett
Sturgill, under #27)

- **AC-23** (questions 1-12): If the database can't be reached or a query
  times out, the screen shows a short "Couldn't load the data, please try
  again" note instead of an error.

## Out of scope

The dashboard deliberately does not:

- Show rents, returns, yields or financing. The sales data cannot support
  them, and the dashboard says so.
- Include condo, co-op or other unit sales, or any sale under $10,000.
- Cover other property types: one-, two- and three-family homes, stores,
  hotels, factories and the like. Only the five types in the brief.
- Forecast or predict 2027 prices or volumes; it shows what has happened.
- Look up individual properties, addresses or deals.
- Show months or seasons, or let the reader pick a year or date range. Every
  comparison is January-September.
- Cover sales before 1 Jan 2023 or after 30 Sep 2026.
- Take uploaded data or typed queries.
