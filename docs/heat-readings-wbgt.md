# Siteward — Heat readings (WBGT)

## Heat readings (WBGT)

This page explains how Siteward records measured heat
readings and the work and rest schedule entered for the site.

- **Heat readings** (`/heat`): OSHA's heat guidance is
  guidance, not a federal heat standard — no federal heat
  standard sets a WBGT limit or work/rest minutes here
  ([OSHA, water/rest/shade](https://www.osha.gov/heat-exposure/water-rest-shade):
  rest breaks lengthen as heat stress rises, and NIOSH and
  ACGIH recommend work/rest cycles as a function of workload
  and WBGT). So the schedule is the manager's: schedule
  bands are entered from the site heat plan — WBGT at or
  above, work minutes and rest minutes dividing the hour
  (the two must add to 60), and the action — with nothing
  preselected. Each reading records site, area, measured-at,
  WBGT and unit (C or F as entered), workload as assessed,
  the clothing adjustment as entered (an explicit 0, never
  a blank filled in), and who measured. Effective WBGT is
  measured WBGT plus the adjustment, computed with Decimal;
  the reading takes the highest entered band for that site
  and unit at or below its effective WBGT, and a reading
  below the lowest band entered is named as such with no
  schedule invented for it. A second live band at the same
  site, unit and threshold is refused, so a reading is
  never counted under two bands. Correcting a reading's
  WBGT or adjustment keeps old -> new and re-matches the
  band; withdraw and restore of readings and bands need a
  reason from the screen. Readings export as CSV
  (`/heat.csv`), one row per reading with effective WBGT,
  band and work/rest minutes. The **heat board**
  (`/heat-board?as_of=YYYY-MM-DD HH:MM`) reads the same
  register per site at the moment the manager enters: live
  readings in a band and below the lowest band entered or
  with no band entered, the in-band share (undefined with no
  live reading), and the latest live reading with its
  effective WBGT and band work/rest; withdrawn readings and
  readings measured after the moment enter no live count,
  and the board exports as CSV with the moment in every row.
  The **measurer board** (`/measurer-board?as_of=YYYY-MM-DD
  HH:MM`) reads the same register per measurer as recorded at
  the moment the manager enters: live readings in a band and
  below the lowest band entered or with no band entered, the
  in-band share (undefined with no live reading by then),
  sites and areas, the highest live effective WBGT per unit,
  and the latest live reading; withdrawn readings and
  readings measured after the moment enter no live count, no
  measurer quota is assumed, and the board exports as CSV
  (`/measurer-board.csv`) with the moment in every row.
