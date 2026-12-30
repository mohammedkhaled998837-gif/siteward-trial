# Siteward — Crane lift plans

## Crane lift plans

This page explains how Siteward records planned crane lifts and
what each lift plan carries.

- **Crane lift plans** (`/lifts`): one record per planned lift —
  site, crane, load and its weight source, radius, and the chart
  capacity at that radius and configuration, all entered by the
  manager from the load chart; the program holds no chart.
  Cranes in construction are
  [29 CFR 1926 Subpart CC](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417):
  rated capacities (load charts) must be readily available in the
  cab (1926.1417(c)(1)), the equipment must not be operated in
  excess of its rated capacity (1926.1417(o)(1)), and the load
  weight must be verified from a recognised source or
  calculation, or by trial hoist where it exceeds 75 percent of
  the maximum rated capacity at the longest radius
  (1926.1417(o)(3)). Percent of chart is load divided by chart
  capacity, computed with Decimal; a load over the entered chart
  capacity is refused by name and nothing is recorded, at
  recording and again at correction. The critical-lift threshold
  percent has no federal value, so the manager enters it per
  plan and nothing is preselected; at or above it the plan is
  flagged critical, and above 75 percent of chart it carries the
  (o)(3) weight-verification flag; both flags follow the exact
  ratio, not the rounded percent shown. A named lift director
  approves the plan before it is recorded complete; correcting
  the load or capacity clears the approval, with old -> new
  kept. Withdraw and restore need a reason from the screen.
  Plans export as CSV (`/lifts.csv`), one row per plan with
  percent of chart and critical flag. Each plan carries a
  pre-lift checklist the manager writes item by item on the
  plan screen — no item is preselected, because
  [1926.1417](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417)
  and the 1926.1412(d) pre-shift inspection set duties, not a
  fixed list. An item is pending until a named person marks
  it done on a date or not applicable with a reason; while
  any live item is pending the plan is neither approved nor
  recorded complete, and the gate is checked again at
  completion. Items correct, reopen, withdraw and restore
  with a reason from the screen, and export as CSV
  (`/lifts-checklist.csv`), one row per item. The lift board
  (`/lift-board?asof=YYYY-MM-DD`) reads the same register per
  site at the date the manager enters — live plans by status
  then, critical by each plan's entered threshold, above 75
  percent of chart, past planned date and not completed with
  the oldest named, pending checklist items, the highest
  percent of chart, and the completed share (undefined with
  no live plan) — and exports as CSV (`/lift-board.csv`), one
  row per site with the as-of date in every row.
  The operator board (`/operator-board?asof=YYYY-MM-DD`)
  reads the same register per operator as recorded at the
  date the manager enters — live plans by status then,
  critical by each plan's entered threshold, above 75
  percent of chart, past planned date and not completed with
  the oldest named, pending checklist items, cranes and
  sites touched, the highest percent of chart, and the
  completed share (undefined with no live plan by then);
  withdrawn and planned-after-as-of plans are counted apart,
  no operator quota is assumed, and it exports as CSV
  (`/operator-board.csv`), one row per operator with the
  as-of date in every row.
  The lift director board (`/lift-director-board?asof=YYYY-MM-DD`)
  reads the same register per lift director as recorded at the
  date the manager enters — live approved plans split approved
  and completed, critical by each plan's entered threshold,
  above 75 percent of chart, past planned date and not
  completed with the oldest named, pending checklist items,
  cranes, sites and operators touched, the highest percent of
  chart, and the completed share (undefined with no live
  approved plan by then); withdrawn and approved-after-as-of
  plans are counted apart, no lift director quota is assumed,
  and it exports as CSV (`/lift-director-board.csv`), one row
  per lift director with the as-of date in every row.
  The crane board (`/crane-board?asof=YYYY-MM-DD`) reads the
  same register per crane as recorded at the date the manager
  enters — live plans by status then, critical by each plan's
  entered threshold, above 75 percent of chart, past planned
  date and not completed with the oldest named, pending
  checklist items, operators and sites touched, the highest
  percent of chart, and the completed share (undefined with
  no live plan by then); withdrawn and planned-after-as-of
  plans are counted apart, no crane quota is assumed, and it
  exports as CSV (`/crane-board.csv`), one row per crane with
  the as-of date in every row.
