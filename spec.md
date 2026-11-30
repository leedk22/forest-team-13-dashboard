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

1. **Which neighborhoods are heating up or cooling off?** Show price movement
   and the number of closed deals side by side. A neighborhood gets a
   "heating" or "cooling" label only with at least **10 deals** in the
   period being compared, in each of the two periods (about 88 of 220
   neighborhoods qualify for 2026).
2. **Has the market bounced back since 2023?** Show sales by year. The
   current year is compared only with the same months of earlier years. The
   data ends 30 Sep 2026, so every year is compared on **January to
   September**.
3. **Which property types are gaining or losing buyer demand?** Walk-ups,
   elevator buildings, offices, warehouses, vacant land (see the category
   mapping below).
4. **Once a location is chosen, where does each dollar buy the most space?**
   Price per square foot.

## Metric definitions

_To be written as a table in step 3. Carried over from the first draft, to be
folded into that table:_

Checked against the `cornerstone` database (299,989 rows, 1 Jan 2023 to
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

- **One deal, counted once.** A multi-property deal appears as several rows
  that each carry the full deal price. Among the rows that pass the two tests
  above, rows with the same sale date, sale price and borough are one deal.
  Group only these rows: a condo or co-op unit that happens to sell at the
  same price on the same day is not part of the deal. There are 1,871 such
  rows in 705 multi-row deals (for example, two Manhattan buildings sold
  together for $75,000,000 on 17 Jun 2026). Counts use deals, not rows.
- **Price per square foot.** For a deal, the deal price divided by the sum of
  `gross_sq_ft` across all its rows. Vacant land has no building area, so land
  uses `land_sq_ft` (lot area) and is labeled that way. Rows with no area are
  left out of price-per-square-foot only, not out of counts.
- These rules are stated on screen.

**Open items from the first draft:**

- The same-date, same-price, same-borough rule was tested. Of the 705
  multi-row deals, 642 sit in one neighborhood and 63 (9%) span neighboring
  neighborhoods, with matching odd prices that point to real portfolio deals.
  A deal is assigned to the neighborhood of its first property for the
  neighborhood views; the Design Lead and Data Lead should confirm this.
- The $10,000 cutoff and the 10-deal minimum are the Spec Lead's choices, set
  after reviewing the data; the Data Lead should confirm them.

## Data sources

_To be written in step 3._

## Screens and interactions

_To be written in step 4._

## Acceptance criteria

_To be numbered AC-1, AC-2, … in step 5. First-draft criteria, unnumbered:_

- Every figure matches an independent SQL answer.
- No excluded sale type appears in any figure.
- A portfolio deal is counted once.
- Year comparisons use the same months.
- No heating/cooling label appears below 10 deals in either period.
- No sale under $10,000 appears in any figure.
- Only the categories in the mapping above appear.

## Out of scope

Anything not needed for the buying decision.

Stated limit: The sales data cannot show rents or returns. The dashboard says so up front.
