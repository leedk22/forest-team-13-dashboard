# Spec: NYC acquisitions dashboard (DRAFT)

**Who and what for:** The Head of Acquisitions sets the 2027 buying budget in
January. The dashboard shows where in the five boroughs, and in which
property types, to put the money.

Source: `briefs/stakeholder-email.md`. Database: `cornerstone`.

## Framed questions

1. **Which neighborhoods are heating up or cooling off?** Show price movement
   and the number of closed deals side by side. A neighborhood gets a
   "heating" or "cooling" label only with at least the minimum number of
   deals (minimum to be set; draft: 10).
2. **Has the market bounced back since 2023?** Show sales by year. The
   current year is compared only with the same months of earlier years.
3. **Which property types are gaining or losing buyer demand?** Walk-ups,
   elevator buildings, offices, warehouses, vacant land.
4. **Once a location is chosen, where does each dollar buy the most space?**
   Price per square foot.

## What counts as a real sale

- Exclude family hand-offs and estate transfers. Draft rule: $0 and nominal
  prices. The Data Lead must confirm how the database marks them.
- Exclude condo and co-op unit sales. The firm buys whole buildings and land.
- Count each deal once. A portfolio deal covering several properties is one
  sale.
- Price per square foot for a multi-property deal = the deal's price divided
  by the total space of all its properties.
- These rules are stated on screen.

## Stated limits

The sales data cannot show rents or returns. The dashboard says so up front.

## Out of scope

Anything not needed for the buying decision.

## Acceptance criteria

Each one becomes a test.

- Every figure matches an independent SQL answer.
- No excluded sale type appears in any figure.
- A portfolio deal is counted once.
- Year comparisons use the same months.
- No heating/cooling label appears below the minimum deal count.

## Open items

- Data Lead to review the database with the Spec Lead and confirm how sales,
  property types, and non-market transfers are recorded.
- Set the minimum deal count.
