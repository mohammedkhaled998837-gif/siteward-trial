# Siteward — First-aid kits

## First-aid kits

This page explains how Siteward records first-aid kits and
the checks that keep each kit complete.

- **First-aid kits** (`/first-aid`): one record per kit —
  site, location, the contents list your site uses, the
  responsible person, the placed date, and the check interval
  in days you enter; nothing is preselected and a blank
  contents list or interval is refused by name.
  [29 CFR 1926.50](https://www.ecfr.gov/current/title-29/section-1926.50)
  (d)(1) requires first aid supplies be easily accessible when
  required, and (d)(2) requires kit contents in a weatherproof
  container with individual sealed packages for each type of
  item, checked by the employer before being sent out on each
  job and at least weekly on each job to ensure expended
  items are replaced. Appendix A to 1926.50 is non-mandatory
  and contents are assessed for the worksite, so the program
  invents no contents list; an interval longer than 7 days is
  flagged against the weekly check in (d)(2) instead of being
  silently accepted. Each check is recorded with an explicit
  complete or missing result: a missing check names the
  missing items and the kit stays incomplete until a later
  complete check, and a complete check cannot name missing
  items. The next check due date is the last standing check
  (or the placed date for a kit never checked) plus the
  entered interval; overdue, incomplete and never-checked
  kits are counted and named in their lists, and one due
  today is marked due today, not overdue. The same kit ID
  twice is refused by name. Check withdraw/restore, kit
  correction (old -> new interval kept on the record) and
  kit withdraw/restore all need a reason from the screen.
  Export (`/first-aid.csv`) writes one row per kit with last
  check, next due date, status and overdue days. The
  **First-aid board** (`/first-aid-board?asof=YYYY-MM-DD`)
  reads live kits per site at the date you enter: overdue, due
  today, and in date by the interval entered for each kit, the
  incomplete and never-checked kits, the not-overdue share
  (undefined for a site with no live kit), the oldest overdue
  due date, and the responsible people to chase by name;
  withdrawn kits are counted apart, kits placed after the
  entered date and checks dated after it enter no count, and
  the board CSV (`/first-aid-board.csv?asof=YYYY-MM-DD`)
  writes one row per site with the as-of date in every row and
  formula-leading cells escaped. The **Kit checker board**
  (`/kit-checker-board?asof=YYYY-MM-DD`) reads the same
  register per checker as recorded at the date you enter:
  live checks split complete and missing, the complete share
  (undefined for a checker with no live check by then), kits
  and sites touched, and the latest live check; withdrawn
  checks, checks on withdrawn kits and checks after the
  entered date are counted apart, and the board CSV
  (`/kit-checker-board.csv?asof=YYYY-MM-DD`) writes one row
  per checker with the date in every row and formula-leading
  cells escaped.
