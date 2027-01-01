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
  drill and nothing is preselected. A mistyped cadence is
  corrected on the drill screen with a reason, naming the old
  and new cadence, so the next due date moves with it; a blank
  cadence or one below 1 day is refused by name. A wrongly
  chosen kind is corrected the same way, old -> new in the
  correction note; a blank or unknown kind is refused by name,
  and once a finding has converted to a corrective action
  naming the recorded kind, changing the kind is refused
  naming that action. A drill recorded against the wrong site
  is corrected the same way, old -> new site in the correction
  note, with the corrected date checked inside the corrected
  site's life and against an identical live drill already
  standing there; a blank or unknown site is refused by name,
  and once a finding has converted to a corrective action
  standing at the recorded site, changing the site is refused
  naming that action. The next drill due date is
  the drill date plus that cadence, and a site whose latest
  live drill is past it is flagged overdue drill, never
  auto-scheduled, and stays named on Today with the site, last
  drill, due date and days overdue until a new drill is
  recorded. On the due date itself the site is named on Today
  as due today, so the drill is not silent until it is overdue. A drill whose headcount still shows missing, or
  with named muster entries still missing, stays named on
  Today with the missing people and their muster points
  until each is accounted for and the headcount corrected
  on the drill screen. Accounted more than expected is refused by
  name. The same finding, owner and due date recorded again for
  one drill is refused naming the standing finding, however the
  words are spelled or spaced, so it is never counted twice.
  A mistyped finding, owner or due date is corrected on the
  drill screen with a reason before conversion, old -> new kept
  in the correction note; correcting onto another standing
  finding, however spelled, due before the drill, blank, or
  unchanged values are refused naming what stands, and a
  converted finding is corrected through its action instead.
  A finding converts into exactly one corrective action,
  linked both ways; converting again is refused naming the
  action that already exists. Converting a finding into an
  identical open action (same title, site, owner and due date)
  is refused naming that action unless separate work is ticked
  with a reason, as creating it by hand is; the finding stays
  unconverted on refusal. Converting due after the site closed
  is refused naming the site and closure date, as creating the
  action by hand is; due on the closure day itself stands.
  Editing that converted action to
  a due date before the drill was held is refused naming the
  drill and both dates, like converting it due then; due on
  the drill date itself stands. A finding past its due date whose
  action is still open — or that was never converted — is
  flagged overdue and counted on the list; closed work is not
  overdue. A finding at or past its due date that was never
  converted — or whose corrective action was later withdrawn —
  stays named on Today with its drill, site, owner and due date
  (and the withdrawn action named) — due today before it turns
  overdue — until a live corrective action carries it in the
  overdue-actions card. The same drill ID recorded twice is refused by
  name, and the identical live drill resubmitted under a new ID is
  refused naming the standing drill; a withdrawn drill does not
  block re-recording, but restoring it or correcting a live drill
  into the standing drill's values is refused the same way. Time,
  headcount, the drill date, the conductor's name, the scenario,
  the assembly point and the notes are corrected from the screen
  with a reason, old -> new kept on the record; notes sent blank
  clear them, since notes are optional at recording, and
  correcting the notes onto a standing identical live drill is
  refused naming it, as recording it would be. The corrected drill
  date stays inside the site's life, not after today and not
  after the earliest standing finding's due date. A correction that
  changes nothing is refused by name and writes no history,
  for the drill counts and for a muster entry's status alike.
  Withdraw and
  restore need a reason, each stays named with its actor and
  date in the correction history after a restore, and a
  withdrawn drill leaves the
  counts and refuses new findings, corrections and conversions
  until restored. A drill whose finding was converted to a live
  corrective action cannot be withdrawn while that action stands;
  the refusal names the drill, the finding and the action, so the
  work never keeps a withdrawn source. Restoring a drill dated
  outside its site's life (for example after the site closed) is
  refused naming the site and the closure date; the drill stays
  withdrawn. Drills export as CSV (`/drills.csv`, or one
  drill at `/drills/<id>.csv`), one row per finding carrying
  evacuation seconds, expected/accounted/missing, next due
  date, overdue flag, the linked action,
  `median_evacuation_seconds` and the correction note naming
  each old -> new value with its reason in every row, so
  corrected words never read as first recorded. The median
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
  the same person counted twice on one drill is refused, however
  the name is written — case and spacing variants are the same
  person on adding and on restoring, while a withdrawn entry does
  not block recording the person again.
  Entries are corrected, withdrawn and restored from the
  screen with a reason, old -> new kept — status, and a mistyped
  person name, muster point, counter or counting time alike,
  with a correction onto a name already counted on the drill
  refused naming that person — and export at
  `/drills/<id>/muster.csv`; a withdrawal and its restore stay
  in the entry's history with reason, actor and date, so a
  restored entry never reads as never withdrawn. The **Muster roll board**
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
  formula-leading cells escaped; a muster point spelled
  with different case or spacing is still one point. The
  **Counter board**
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
  formula-leading cells escaped; a respelled scenario
  counts once, and kinds and conductors are counted by
  identity;
  withdrawn entries, entries on withdrawn drills, and later
  drills are counted apart, no counting quota or
  accounted-share target is assumed because 1926.35 names no
  counter and sets no share to reach, and its CSV
  (`/counter-board.csv?asof=YYYY-MM-DD`) writes one row per
  counter with the day named in every row and
  formula-leading cells escaped. A counter whose name is
  spelled with different case or spacing is still one
  counter, and a respelled muster point is still one point.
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
  is assumed. A conductor recorded again with different case
  or spacing is the same conductor and counts once, under the
  spelling first recorded. It exports as CSV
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
  A point recorded again with different case or spacing is
  the same point and counts once, under the spelling first
  recorded; conductors and scenarios likewise.
  It exports as CSV
  (`/assembly-point-board.csv?asof=YYYY-MM-DD`), one row per
  assembly point with the as-of date in every row and
  formula-leading cells escaped.
