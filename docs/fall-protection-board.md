# Siteward — Fall protection board

## Fall protection board

This page explains the board that shows each work-at-height
area and whether it is ready today.

- **Fall protection board** (`/fall-board`): every
  work-at-height area in one state for today — not ready
  first (with what is wrong named), then overdue, check due
  today and never checked, then ready — with the ready share
  undefined when there are no live areas. Each area records
  the protection system as you name it, the competent person
  and the check interval in days **you enter**; readiness
  checks are recorded from the board or the area screen,
  ready or not ready as found, and a not-ready check must
  name the findings. [29 CFR
  1926.501](https://www.ecfr.gov/current/title-29/section-1926.501)
  requires fall protection where employees work at height
  and [29 CFR
  1926.502](https://www.ecfr.gov/current/title-29/section-1926.502)
  sets the criteria for the systems; no paragraph sets a
  check interval for an area, so the interval and the system
  wording are yours and nothing is preselected. The same
  area ID twice (written with different case or spacing it is
  still the same ID, refused naming the standing spelling), a
  second live area at the same location on
  one site (the location written with different case or
  spacing is the same location, at create, correction and
  restore alike; a withdrawn area does not block
  re-recording), a check before the area opened or dated in the
  future, and writes on a withdrawn area are refused by
  name: a withdrawn check is not restored onto its withdrawn
  area and a live check is not corrected while its area is
  withdrawn, so no live check stands on a withdrawn area to
  revive when the area is restored (withdrawing a check stays
  allowed). The same check ID twice (written with different case
  or spacing it is still the same ID) is refused naming the
  standing spelling. An area opened, or a check recorded,
  before its site opened or after it closed is refused
  naming the site and the date, and closing a site cannot
  strand a recorded fall check, and restoring a withdrawn
  area or check opened or recorded outside its site's life
  is refused naming the site and the date, the record
  staying withdrawn; restoring an area whose standing check
  is dated outside its site's life is refused the same way,
  so the check does not revive with the area. A check identical to a live one (same
  date, checker,
  result and findings) under a new ID is refused naming the
  standing check, and a check ID respelled with different case
  or spacing from a recorded one is refused naming the recorded
  spelling; a withdrawn check does not block
  re-recording, and restoring it over the re-recorded check
  is refused. Correct, withdraw and restore work from the screen
  with a reason, corrections keeping old -> new, for areas
  and checks alike; a correction sent with the values
  already recorded is refused by name and writes no history. Areas export as CSV
  (`/fall-board.csv`), one row per area with its status,
  next due date and the correction history naming every
  old -> new correction with its reason. An area whose check falls due today, or is
  overdue, stays named on Today until a check is recorded,
  and an opened area that has never been checked stays named
  on Today from its opened date until its first check is
  recorded.
  The **Fall checker board**
  (`/fall-checker-board?asof=YYYY-MM-DD`) reads the same
  register per checker as recorded at the date you enter:
  live checks split ready and not ready, the ready share
  (undefined for a checker with no live check by then), areas
  and sites touched, and the latest live check; withdrawn
  checks, checks on withdrawn areas and checks after the
  entered date are counted apart, and the board CSV
  (`/fall-checker-board.csv?asof=YYYY-MM-DD`) writes one row
  per checker with the date in every row and formula-leading
  cells escaped. A checker recorded under a respelled name
  (different case or spacing) is one checker on the board,
  under the first recorded spelling.
