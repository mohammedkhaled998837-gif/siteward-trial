# Siteward — Electrical inspection board

## Electrical inspection board

This page explains the board that shows electrical inspections
and what is due or overdue.

- **Electrical inspection board** (`/electrical-board`):
  distribution panels, temporary supplies, generators and other
  electrical installations per site and location, each with the
  inspection interval in days **you enter**, its basis and who
  decided it; kind and interval are never preselected.
  [29 CFR 1926.20(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20)
  requires frequent and regular inspections by designated
  competent persons and
  [1926.405](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.405)
  covers electrical installations; neither sets a general
  re-inspection interval for panels, supplies or generators, so
  the entered interval is your site program's own and is never
  presented as an OSHA interval. Record each inspection pass or
  fail as found; a fail names the defect and the installation is
  do-not-use until a later pass. The board counts live, current,
  due today, overdue (with days), failed do-not-use and never
  inspected, with the current share undefined when there are no
  live installations; next due is the latest inspection (or the
  in-service date) plus the entered interval. The same
  installation ID twice, a second live installation of the same
  kind at the same site and location, the same inspection ID
  twice, and the same inspector inspecting the same installation
  twice on one date are refused by name, as are inspections
  before the in-service date or after today. Correct, withdraw
  and restore installations and inspections from the screen with
  a reason, corrections keeping old -> new. The board exports as
  CSV (`/electrical-board.csv`), one row per installation.
  GFCI / assured-grounding tests (1926.404) and electrical work
  permits (1926.417) stay on their own pages.
  The electrical inspector board
  (`/electrical-inspector-board?asof=YYYY-MM-DD`) reads the
  same inspections per inspector as recorded at the date you
  enter: live split pass and fail, the pass share undefined
  with no live inspection, installations and sites, and the
  latest live inspection, with withdrawn, on withdrawn
  installations, and after the entered date counted apart,
  and the board CSV
  (`/electrical-inspector-board.csv?asof=YYYY-MM-DD`) writes
  one row per inspector with the date in every row and
  formula-leading cells escaped.
