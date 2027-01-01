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
  twice on one date are refused by name — a respelled inspector
  name is the same inspector, a respelled location is the
  same location at create, correct and restore, and a respelled
  installation or inspection ID is the same record — as are inspections
  before the in-service date or after today, and an installation
  entering service or an inspection dated before its site opened
  or after it closed, refused naming the site and the date;
  restoring an installation that entered service outside its
  site's life is likewise refused naming the site and the
  closure date, and it stays withdrawn; restoring one whose
  standing inspection is dated outside its site's life is
  refused the same way, so the inspection does not revive
  with the installation;
  closing a site cannot strand a recorded electrical inspection.
  Correct, withdraw and restore installations and inspections
  from the screen (restoring an inspection on a withdrawn
  installation is refused naming the installation and its
  withdrawal until the installation is restored, so no live
  inspection stands on a withdrawn installation) with
  a reason, corrections keeping old -> new; an installation or
  inspection correction that changes nothing is refused by name
  and writes no history.
  The board exports as
  CSV (`/electrical-board.csv`), one row per installation,
  with the correction history named in its correction_note
  column so a corrected spelling keeps the first entry named.
  An installation due today is named on the Today page until
  a pass is recorded, before it is overdue tomorrow; a
  never-inspected installation whose entered interval from its
  in-service date has run out is named there too, as never
  inspected and due or overdue, until a first inspection is
  recorded.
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
  formula-leading cells escaped. A respelled inspector name
  is the same inspector on the board, under the first
  recorded spelling.
