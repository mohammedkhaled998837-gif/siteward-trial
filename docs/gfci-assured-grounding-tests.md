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
  pass, and a pass cannot name a defect. The next test due
  date is the last standing test (or the in-service date for
  an item never tested) plus the entered months; overdue,
  do-not-use and never-tested items are counted and named in
  their lists, and one due today is marked due today, not
  overdue. The same item ID twice is refused by name. Test
  withdraw/restore, item correction (old -> new interval
  kept on the record) and item withdraw/restore all need a
  reason from the screen. Export (`/gfci.csv`) writes one row
  per item with last test, next due date, status, overdue
  days and any interval-cap flag.
  The **GFCI board** (`/gfci-board?asof=YYYY-MM-DD`) reads
  the same register per site at the date you enter: live
  items overdue, due today, and in date, the not-overdue
  share (undefined for a site with no live item), do-not-use
  items whose last standing test by then failed, never-tested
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
  escaped.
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
  reads the same training register per trainer as recorded (a
  blank trainer named not recorded, never merged into a
  person) at the date and alert horizon you enter: live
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
  cases dated after the date are apart. Board CSV
  (`/treatment-facility-board.csv?asof=YYYY-MM-DD`) writes one
  row per facility with the date in every row and
  formula-leading cells escaped.
