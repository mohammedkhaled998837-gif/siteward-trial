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
  approves the plan before it is recorded complete; an approval
  dated before its site opened or after it closed is refused
  naming the site and that date, closing a site before a
  standing approval is refused naming it, and restoring a
  withdrawn approved plan after closure stays withdrawn. A
  mistyped approval date is correctable on the plan screen
  with old -> new kept, still inside the site's life, never
  before a decided checklist item and never after a recorded
  completion.
  A mistyped radius is correctable on the plan screen with
  old -> new kept; correcting it clears the approval, which was
  given at the typed radius.
  Correcting the load, capacity or planned date (for example a
  weather
  postponement) clears the approval, with old -> new kept, and
  the past-planned-date list follows the corrected date.
  Resubmitting the correction with the recorded load, capacity
  and planned date is refused by name; the approval stands and
  no history entry is written.
  Withdraw and restore need a reason from the screen. The
  identical live plan resubmitted under a new plan ID is
  refused naming the standing plan, so one lift is never
  counted twice; a withdrawn plan does not block
  re-recording. Correcting a plan's operator, load, capacity
  or planned date into a plan identical to a standing one is
  refused the same way and the plan stands, and restoring a
  withdrawn plan after an identical one was re-recorded is
  refused naming the standing plan. A lift planned before its site opened or
  after it closed is refused naming the site and that date,
  and closing a site before a standing lift plan is refused
  naming it. Restoring a withdrawn plan planned outside its
  site's life is refused the same way, and the plan stays
  withdrawn.
  A lift planned for today and neither completed nor withdrawn
  is named on Today until an outcome is recorded or its
  planned date is corrected.
  Plans export as CSV (`/lifts.csv`), one row per plan with
  percent of chart, critical flag and the correction history
  naming old -> new and the reason. Each plan carries a
  pre-lift checklist the manager writes item by item on the
  plan screen — no item is preselected, because
  [1926.1417](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417)
  and the 1926.1412(d) pre-shift inspection set duties, not a
  fixed list. An item is pending until a named person marks
  it done on a date or not applicable with a reason; while
  any live item is pending the plan is neither approved nor
  recorded complete, and the gate is checked again at
  completion; approval and completion also refuse a date
  before a live item was decided, naming that item, and a
  completion dated before the site opened or after it closed
  is refused naming the site, as closing the site before a
  standing completion is refused naming it. Deciding an item
  (done or not applicable) dated before its site opened or
  after it closed is refused naming the site and that date, a
  withdrawn decided item restored after closure stays withdrawn,
  and closing a site before a standing checklist decision is
  refused naming that check. Items correct, reopen, withdraw and restore
  with a reason from the screen; correcting the wording of a
  done or not-applicable item reopens it as pending, because
  that decision was made for the old check, and resubmitting
  the recorded wording is refused. The same check under a new
  item ID — respelled or not — is refused naming the standing
  item, at adding, correcting and restoring alike, so one check
  never counts twice; a withdrawn item does not block it. Items export as CSV
  (`/lifts-checklist.csv`), one row per item, with the
  correction history and withdraw reason naming old -> new,
  the reason and who recorded it. Withdrawing or restoring a
  plan appends the reason, actor and date to the plan history
  shown on its screen and in the lifts CSV, so a restored plan
  still names why it was withdrawn. Withdrawing or restoring a
  checklist item likewise appends to the item history, so a
  restored item still names why it was withdrawn. The lift board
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
  per lift director with the as-of date in every row. A lift
  director, crane, or operator recorded with different case or
  spacing is the same one on this board, named as first
  recorded.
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
  the as-of date in every row. An operator or crane typed
  respelled (case or spacing) is the same one and counts once
  under the first recorded spelling on both boards.
A mistyped critical-lift threshold percent is corrected from the plan screen with a reason, under the same positive-and-at-most-100 guard as recording it; old -> new stays named, the critical flag follows the corrected threshold, and the approval resets because it was given under the wrong flag. A completed or withdrawn plan's threshold is no longer corrected.
A mistyped crane name is corrected from the plan screen with a reason; old -> new stays named, and the approval resets because it was given for the typed crane, whose chart the capacity was read from. A completed or withdrawn plan's crane is no longer corrected.
A mistyped weight unit is corrected from the plan screen with a reason; old -> new stays named, the figures stand, a correction onto an identical standing plan is refused naming it, and the approval resets because it was given for figures in the typed unit. A completed or withdrawn plan's weight unit is no longer corrected. A mistyped weight source is corrected the same way, with the approval resetting because it was given on the typed source.
A misspelled operator name is corrected from the plan screen with a reason; the old name stays named in the correction note, and the load, capacity and approval stand.
A misspelled lift director name is corrected the same way; the approval date stands and the old name stays named in the correction note. The correction note, naming every old value and its reason, exports in the `correction_note` column of `/lifts.csv`.
