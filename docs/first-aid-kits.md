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
  today is marked due today, not overdue; a kit with no
  standing check is named on Today from its placed date until
  its first standing check, even inside its entered interval.
  A kit placed or a
  check dated before its site opened or after it closed is
  refused naming the site and the opening or closure date, and
  restoring a withdrawn kit placed outside its site's life is
  refused the same way, the kit staying withdrawn, as is
  restoring a withdrawn kit whose standing check is dated
  outside its site's life (for example after the site closed
  while the kit stood withdrawn), naming the site and the
  closing date, while a withdrawn check does not block the kit
  restore, restoring a
  withdrawn check dated outside its site's life (for example
  after the site closed while the check stood withdrawn) is
  refused naming the site and the closing date, the check
  staying withdrawn, restoring a check onto its withdrawn kit
  is refused naming the kit, so no check stands live on a
  withdrawn kit or revives with it unasked (restore the kit
  first, then the check), and
  closing a site earlier than a standing check is refused
  naming that check. The same kit ID
  twice is refused by name, however it is respelled with extra
  spaces, and resubmitting an identical
  live check (same date, checker, result, missing items and
  notes) is refused naming the standing check; a withdrawn
  check does not block re-recording it, but restoring it or
  correcting another standing check into it is refused naming
  the standing check, so one check is never counted twice. Check withdraw/restore, kit
  correction (old -> new kit ID, site, location, contents, responsible person,
  placed date and interval kept on the record and in the export;
  a mistyped kit ID is corrected to an ID no other kit carries,
  however respelled, and a kit recorded against the wrong site is corrected to a recorded
  site whose life contains its placed date and standing checks,
  a corrected placed date must still be inside the site's life,
  not in the future, and not after a standing check, which is
  named on refusal, each
  correction keeping the ones before it) and
  kit withdraw/restore all need a reason from the screen, and each
  withdraw and restore stays named in the record history (the kit's
  in the export too) after the kit or check is restored.
  Submitting a kit correction with every recorded value is
  refused naming the kit, and no history entry is written.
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
  formula-leading cells escaped. A responsible person respelled
  with different case or spacing is the same person, counted
  once under the first entered spelling. The **Kit checker board**
  (`/kit-checker-board?asof=YYYY-MM-DD`) reads the same
  register per checker as recorded at the date you enter:
  live checks split complete and missing, the complete share
  (undefined for a checker with no live check by then), kits
  and sites touched, and the latest live check; withdrawn
  checks, checks on withdrawn kits and checks after the
  entered date are counted apart, and the board CSV
  (`/kit-checker-board.csv?asof=YYYY-MM-DD`) writes one row
  per checker with the date in every row and formula-leading
  cells escaped. A checker respelled with different case or
  spacing is the same checker, counted once under the first
  entered spelling.

A kit whose entered check falls due today is named on the Today morning list as due today, not overdue, until a complete check is recorded. A checker name, check date, result or missing-items list typed wrong on a check is corrected from the kit screen with a reason; the old and new values and the reason stay named on the check, each correction keeping the ones before it. A corrected date must still be on or after the placed date, not after today and inside the site's life, a missing result must name what is missing and a complete result must name nothing, and the next due date and incomplete flag follow the corrected check.
