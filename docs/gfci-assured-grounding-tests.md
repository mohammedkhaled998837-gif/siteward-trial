# Siteward — GFCI / assured grounding tests

## GFCI / assured grounding tests

This page explains how Siteward records ground-fault and
assured-grounding tests for cord sets and receptacles.

- **GFCI / assured grounding tests** (`/gfci`): one record per
  cord set, receptacle or cord-and-plug item — site, location,
  description, the protection route you declare, whether it is
  fixed and not exposed to damage, the competent person, the
  in-service date, and the test interval in months you enter;
  nothing is preselected and a blank route or interval is
  refused by name.
  [29 CFR 1926.404](https://www.ecfr.gov/current/title-29/section-1926.404)
  (b)(1)(i) allows either ground fault circuit interrupters
  under (b)(1)(ii) — approved GFCIs for personnel protection
  on all 120-volt, single-phase, 15- and 20-ampere receptacle
  outlets not part of the permanent wiring and in use by
  employees — or an assured equipment grounding conductor
  program under (b)(1)(iii), with a written program at the
  jobsite, designated competent persons, visual inspection
  before each day's use, continuity and correct-attachment
  tests, and tests recorded. Assured-grounding tests are due
  before first use, before return to service after repairs,
  before use after a suspected-damage incident, and at
  intervals not exceeding 3 months — 6 months for cord sets
  and receptacles fixed and not exposed to damage
  ((b)(1)(iii)(E)); an entered interval longer than that cap
  is flagged instead of being silently accepted. For GFCI
  items the paragraph sets no test interval, so the entered
  interval is your site program's own. Each test is recorded
  with its kind, trigger and an explicit pass or fail: a fail
  names the defect and the item is do-not-use until a later
  pass of the same kind — a pass of another kind (for example
  correct attachment after a failed continuity test) does not
  clear the fail, on the register, the board, Today, or the
  CSV — and a pass cannot name a defect. The next test due
  date is the earliest due date over the kinds the declared
  route requires — continuity and correct attachment for
  assured grounding, the trip test for a GFCI — each from its
  latest standing test of that kind (or the in-service date
  for a kind never recorded) plus the entered months, so a
  later test of one kind never pushes the other kind's due
  date out; overdue,
  do-not-use and never-tested items are counted and named in
  their lists, and one due today is marked due today, not
  overdue, and stays named on Today until a pass is recorded.
  An assured-grounding item with a required kind never recorded
  stays named on Today from its in-service date until that kind
  is recorded, because those tests are due before first use; a
  GFCI item is named by its entered interval alone.
  The same item ID twice is refused by name, including the ID
  respelled with different case or spacing, the identical
  live item under a new ID is refused naming the standing
  item (a withdrawn item does not block re-recording it, and
  correcting or restoring into an identical live item is
  refused the same way), and the identical
  standing test resubmitted is refused naming the standing
  test; a withdrawn test does not block re-recording, and
  restoring that withdrawn test beside its identical standing
  copy is refused naming the standing test, so one trip test
  never counts twice. A withdrawn test is not restored onto
  its withdrawn item, refused naming the item, so no live test
  stands on a withdrawn item to revive when the item is
  restored (withdrawing a test stays allowed). An item
  entering service or a test dated before its site opened or
  after it closed is refused naming the site and the date, and
  closing a site cannot strand a recorded test; restoring a
  withdrawn item or test dated outside its site's life is
  refused the same way and it stays withdrawn; restoring an
  item whose standing test is dated outside its site's life
  is refused the same way, so the test does not revive with
  the item. Test
  withdraw/restore, item correction (old -> new location,
  description, competent person, in-service date and interval
  kept on the
  record and in the CSV correction_note, earlier corrections
  not erased) and item
  withdraw/restore all need a
  reason from the screen, and each withdraw/restore event
  stays named with its reason, actor, and date in the item
  history and CSV correction_note after a restore. A
  correction resubmitted with the recorded values unchanged
  is refused by name and writes no
  history. A corrected in-service date is refused blank, in
  the future, outside the site's life, or after the earliest
  standing test, naming that test, so no test stands before
  the item entered service. Export (`/gfci.csv`) writes one row
  per item with last test, next due date, status, overdue
  days and any interval-cap flag.
  The **GFCI board** (`/gfci-board?asof=YYYY-MM-DD`) reads
  the same register per site at the date you enter: live
  items overdue, due today, and in date, the not-overdue
  share (undefined for a site with no live item), do-not-use
  items with a standing failed test of any kind by then,
  never-tested
  and interval-cap-flagged items, the protection routes, and
  the oldest overdue item by name; withdrawn items are apart
  and items in service after the date and tests after it
  enter no count. Board CSV (`/gfci-board.csv?asof=YYYY-MM-DD`)
  writes one row per site with the date in every row and
  formula-leading cells escaped.
  The **Tester board** (`/tester-board?asof=YYYY-MM-DD`) reads
  the same register per tester as recorded at the date you
  enter: live tests split pass and fail, the pass share
  (undefined for a tester with no live test by then), items
  touched, sites covered, and the latest live test by name;
  withdrawn and after-date tests are apart, and no test quota
  or pass-rate target is assumed. Board CSV
  (`/tester-board.csv?asof=YYYY-MM-DD`) writes one row per
  tester with the date in every row and formula-leading cells
  escaped. A tester respelled with different case or spacing
  is the same tester and keeps one row under the first
  spelling recorded.
  The **Training board**
  (`/training-board?asof=YYYY-MM-DD&horizon_days=N`) reads the
  training register per site (the worker's site) at the date
  and alert horizon you enter: live records expired,
  trigger-due, expiring, and current by each record's entered
  expiry/review or trigger date (1926.21(b)(2) sets no general
  validity period), the in-date share (undefined for a site
  with no live record), and the oldest expired record by name;
  withdrawn and superseded records are apart, records trained
  after the date enter no count, and records whose worker has
  no site are named unassigned. Board CSV
  (`/training-board.csv?asof=YYYY-MM-DD&horizon_days=N`) writes
  one row per site with the date and horizon in every row and
  formula-leading cells escaped.
  The **Trainer board** (`/trainer-board?asof=YYYY-MM-DD&horizon_days=N`)
  reads the same training register per trainer (a trainer
  typed respelled, case or spacing, is the same trainer and
  counts once under the first recorded spelling; a blank
  trainer named not recorded, never merged into a person)
  at the date and alert horizon you enter: live
  records expired, trigger-due, expiring, and current by each
  record's entered expiry/review or trigger date (1926.21(b)(2)
  sets no general validity period and no trainer quota), the
  in-date share (undefined for a trainer with no live record),
  topics and workers touched, and the oldest expired record
  by name; withdrawn and superseded records are apart and
  records trained after the date enter no count. Board CSV
  (`/trainer-board.csv?asof=YYYY-MM-DD&horizon_days=N`) writes
  one row per trainer with the date and horizon in every row
  and formula-leading cells escaped.
  The **Case board** (`/case-board?asof=YYYY-MM-DD`) reads the
  incidents register per site at the date you enter: live,
  recordable and DART (H+I) cases, G/H/I/J outcomes and K/L
  days as the log figures read them (1904.7 sets the general
  recording criteria and outcome classification,
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.7>),
  the DART share of recordable cases (undefined for a site
  with no recordable case), cases still undecided named by
  case number only, and decided cases that are not
  recordable; withdrawn cases are apart and cases dated after
  the date enter no count. Board CSV
  (`/case-board.csv?asof=YYYY-MM-DD`) writes one row per site
  with the date in every row and formula-leading cells
  escaped.
  The **Treatment facility board**
  (`/treatment-facility-board?asof=YYYY-MM-DD`) reads the same
  incidents register per treatment facility as recorded (a
  Form 301 field; an empty facility named not recorded, never
  merged into a facility) at the date you enter: live cases
  split treated in ER, inpatient (reported separately under
  1904.39), and neither, the ER share (undefined for a
  facility with no live case), sites and case types, and the
  latest live case by case number only, with no facility
  quota or ER-share target assumed; withdrawn cases and
  cases dated after the date are apart. One facility
  respelled (case or spacing) is one row, under the first
  spelling recorded. Board CSV
  (`/treatment-facility-board.csv?asof=YYYY-MM-DD`) writes one
  row per facility with the date in every row and
  formula-leading cells escaped.

Recording the same live test again (same date, tester, kind,
trigger, result, defect and notes) is refused naming the item,
so one check is never counted twice; a withdrawn test does not
block recording it again.
