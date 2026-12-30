# Siteward — Emergency drills

## Emergency drills

This page explains how Siteward records emergency drills and
their results at each site.

- **Emergency drills** (`/drills`): one record per drill — site,
  date, kind (fire or emergency evacuation, chosen, never
  assumed), who conducted it, the scenario, the assembly point,
  the evacuation time in seconds as measured, and the headcount:
  expected, accounted, and missing computed as expected minus
  accounted, never typed. 29 CFR 1926.35(b)(3) requires the
  emergency action plan to include procedures to account for
  all employees after emergency evacuation has been completed,
  and 1926.35(e) covers training and reviewing the plan
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35>);
  that text sets no drill frequency and no evacuation-time
  target, so the manager enters the cadence in days for each
  drill and nothing is preselected. The next drill due date is
  the drill date plus that cadence, and a site whose latest
  live drill is past it is flagged overdue drill, never
  auto-scheduled. Accounted more than expected is refused by
  name. A finding converts into exactly one corrective action,
  linked both ways; converting again is refused naming the
  action that already exists. A finding past its due date whose
  action is still open — or that was never converted — is
  flagged overdue and counted on the list; closed work is not
  overdue. The same drill ID recorded twice is refused by
  name. Time and headcount are corrected from the screen with
  a reason, old -> new kept on the record; withdraw and
  restore need a reason, and a withdrawn drill leaves the
  counts and refuses new findings, corrections and conversions
  until restored. Drills export as CSV (`/drills.csv`, or one
  drill at `/drills/<id>.csv`), one row per finding carrying
  evacuation seconds, expected/accounted/missing, next due
  date, overdue flag, the linked action and
  `median_evacuation_seconds` in every row. The median
  evacuation time beside the live-drill count is the middle
  measured time of the live drills, or the mean of the two
  middle times for an even count (NIST/SEMATECH e-Handbook of
  Statistical Methods, section 1.3.5.1,
  <https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm>);
  withdrawn drills are outside it, no live drill is undefined
  (blank in the CSV), never 0, and no evacuation-time target
  is set against it, because 1926.35 sets none. Each drill also
  carries the muster headcount by name: person, muster point,
  accounted or missing chosen explicitly, who counted and at
  what time — all entered by the manager, since
  1926.35(b)(3) requires accounting for all employees but
  names no muster point or counting time. The drill screen
  counts named/accounted/missing overall and per muster point
  and says whether the named count matches the drill totals;
  the same person counted twice on one drill is refused.
  Entries are corrected, withdrawn and restored from the
  screen with a reason, old -> new kept, and export at
  `/drills/<id>/muster.csv`. The **Muster roll board**
  (`/muster-board?asof=YYYY-MM-DD`) reads the same drills and
  named muster across sites: each site's latest standing drill
  on or before the day you choose, expected/accounted/missing,
  the accounted share (Decimal, undefined when expected is
  zero), named accounted and missing with the missing people
  named, the unnamed gap, and the next drill due date from the
  entered cadence with overdue sites flagged; a site with no
  standing drill by then is named apart, and withdrawn or
  later drills enter no count. It exports as CSV
  (`/muster-board.csv?asof=YYYY-MM-DD`), one row per site with
  the day named in every row and formula-leading cells escaped.
  The **Muster point board**
  (`/muster-point-board?asof=YYYY-MM-DD`) reads the same named
  muster per muster point as recorded across live drills held
  by the day you choose: named, accounted and missing, the
  accounted share (Decimal, undefined when a point has no live
  named entry), drills and sites covered, and the latest live
  drill; withdrawn entries, entries on withdrawn drills, and
  later drills are counted apart, and its CSV
  (`/muster-point-board.csv?asof=YYYY-MM-DD`) writes one row
  per point with the day named in every row and
  formula-leading cells escaped. The **Counter board**
  (`/counter-board?asof=YYYY-MM-DD`) reads the same named
  muster per counter as recorded across live drills held by
  the day you choose: named, accounted and missing with the
  missing people named, the accounted share (Decimal,
  undefined when a counter has no live named entry), drills,
  sites and muster points covered, and the latest live drill;
  The **Scenario board**
  (`/scenario-board?asof=YYYY-MM-DD`) reads the same drills
  per scenario as recorded: live drills split fully
  accounted and with missing, expected and accounted
  headcounts, the accounted share (Decimal, undefined when
  a scenario has no live drill), sites, kinds and
  conductors touched, and the latest live drill; withdrawn
  and later drills are counted apart, no scenario quota or
  accounted-share target is assumed, and its CSV
  (`/scenario-board.csv?asof=YYYY-MM-DD`) writes one row
  per scenario with the day named in every row and
  formula-leading cells escaped;
  withdrawn entries, entries on withdrawn drills, and later
  drills are counted apart, no counting quota or
  accounted-share target is assumed because 1926.35 names no
  counter and sets no share to reach, and its CSV
  (`/counter-board.csv?asof=YYYY-MM-DD`) writes one row per
  counter with the day named in every row and
  formula-leading cells escaped.
  The **drill board** (`/drill-board`)
  reads the same register per site at a date the manager enters:
  the latest live drill, its next due date from the entered
  cadence, overdue, due today, or in date at that date, the
  accounted share (undefined for a site with no live drill, and
  such sites are named), and open and overdue findings;
  withdrawn drills are counted apart, and drills after the
  entered date enter no count. No drill frequency and no
  evacuation-time target is assumed, because 1926.35 sets
  neither. Board CSV (`/drill-board.csv?asof=YYYY-MM-DD`) writes
  one row per site with the as-of date in every row and
  formula-leading cells escaped. The **Conductor board**
  (`/conductor-board?asof=YYYY-MM-DD`) reads the same register
  per conductor as recorded at the date you enter: live drills
  held by then, expected and accounted headcounts and the
  accounted share (Decimal, undefined when nothing was
  expected), sites covered, findings and conversions, and the
  latest live drill named; withdrawn drills and drills after
  the entered date are counted apart, and no conductor quota
  is assumed. It exports as CSV
  (`/conductor-board.csv?asof=YYYY-MM-DD`), one row per
  conductor with the as-of date in every row and
  formula-leading cells escaped. The **Assembly point board**
  (`/assembly-point-board?asof=YYYY-MM-DD`) reads the same
  register per assembly point as recorded at the date you
  enter: live drills held by then, fully accounted and with
  missing, expected, accounted and missing headcounts and the
  accounted share (Decimal, undefined when nothing was
  expected), sites, kinds, conductors and scenarios covered,
  the latest live drill named, and the fastest live evacuation
  time as measured; withdrawn drills and drills after the
  entered date are counted apart, and no assembly-point quota,
  accounted-share target, or evacuation-time target is assumed
  because 1926.35 names no point and sets no share or time.
  It exports as CSV
  (`/assembly-point-board.csv?asof=YYYY-MM-DD`), one row per
  assembly point with the as-of date in every row and
  formula-leading cells escaped.
