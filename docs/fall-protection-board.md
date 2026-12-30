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
  area ID twice, a second live area at the same location on
  one site, a check before the area opened or dated in the
  future, and writes on a withdrawn area are refused by
  name. Correct, withdraw and restore work from the screen
  with a reason, corrections keeping old -> new, for areas
  and checks alike. Areas export as CSV
  (`/fall-board.csv`), one row per area with its status and
  next due date. The **Fall checker board**
  (`/fall-checker-board?asof=YYYY-MM-DD`) reads the same
  register per checker as recorded at the date you enter:
  live checks split ready and not ready, the ready share
  (undefined for a checker with no live check by then), areas
  and sites touched, and the latest live check; withdrawn
  checks, checks on withdrawn areas and checks after the
  entered date are counted apart, and the board CSV
  (`/fall-checker-board.csv?asof=YYYY-MM-DD`) writes one row
  per checker with the date in every row and formula-leading
  cells escaped.
