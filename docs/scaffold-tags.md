# Siteward — Scaffold tags

## Scaffold tags

This page explains how Siteward records a tag for each
scaffold and the inspections behind that tag.

- **Scaffold tags** (`/scaffolds`): one tag per scaffold — tag
  ID, site, location, description, erected date, the named
  competent person, and the inspection interval in days
  **you enter** for it; no interval is preselected.
  [29 CFR 1926.451(f)(3)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.451)
  requires scaffolds and scaffold components to be inspected
  for visible defects by a competent person before each work
  shift and after any occurrence that could affect structural
  integrity, and [1926.32(f)](https://www.ecfr.gov/current/title-29/section-1926.32)
  defines a competent person as one capable of identifying
  existing and predictable hazards and authorized to take
  prompt corrective measures. No paragraph requires a tag or
  sets a tag-validity interval, so the tag and the interval
  are yours, and this register does not replace the
  before-shift inspection. A scaffold erected, or an inspection
  dated, before its site opened or after it closed is refused
  naming the site and its opening or closure date. Restoring a
  scaffold erected outside its site's life (for example after
  the site closed) is refused naming the site and the closure
  date, and the scaffold stays withdrawn. Restoring a
  withdrawn inspection dated outside its site's life (for
  example after the site closed before the inspected date) is
  likewise refused naming the site and the closure date, and
  the inspection stays withdrawn. Restoring a withdrawn
  inspection dated before the scaffold's erected date (for
  example after the erected date was corrected past it) is
  refused naming both dates, and the inspection stays
  withdrawn until the erected date is corrected back. Each
  inspection records its date,
  the competent person who made it, an explicit pass or fail
  (never preselected), and the findings — a fail must name
  what failed. A scaffold whose latest standing inspection
  failed is listed **do not use** until a later pass; the
  next inspection due date is the latest standing inspection
  (or the erected date, if none) plus your interval, and
  overdue and never-inspected scaffolds are named; a scaffold
  whose inspection is due today is named on Today that morning,
  before it becomes overdue, and a scaffold that has never been
  inspected is named on Today from its erected date until its
  first inspection stands, not only once its interval passes. The same
  tag twice (respelling a standing tag with extra spaces or
  different case, at creation or by correcting another
  scaffold's tag onto it, is still the same tag), the identical live scaffold under a new tag
  (same site, location, description, erected date, competent
  person, interval and notes; a withdrawn scaffold does not
  block re-recording it, and correcting or restoring into an
  identical live scaffold is likewise refused), or the same
  inspection (scaffold, date,
  competent person, result and findings) twice, is refused
  by name, and respelling the competent person or findings
  with extra spaces or different case is still the same
  inspection; a reinspection the same day after a fix, with a
  different result or findings, is a new inspection. Correcting the
  interval, replacing a lost tag, or correcting a mistyped
  erected date (still inside the site's life, not in the
  future, and not after the earliest standing inspection),
  register competent-person name, location, description or site
  (the corrected site's life must cover the erected date and
  every standing inspection) shows
  old -> new with
  its reason, every correction stays named beside the ones
  before it on the scaffold page and in the CSV
  `correction_note` column, and the inspection history and due date stay
  with the scaffold; a mistyped standing inspection result or
  findings is likewise corrected from the scaffold page (a fail
  must name what failed, a withdrawn inspection is restored
  first, and correcting onto an identical standing inspection
  is refused), so a fail typed as pass stops standing in
  service; its inspected date and competent person are
  corrected on the same form under the recording rules (not
  before the erected date, not in the future, inside the
  site's life), so a date typed late stops hiding an overdue
  scaffold behind a later due date; resubmitting a correction with the value
  already recorded is refused by name and writes no history;
  withdrawing or restoring a
  scaffold or an inspection needs a reason from the screen,
  both scaffold events stay named with reason and actor in the
  correction history on the scaffold page and in the CSV, so a
  restored scaffold never reads as if it was never withdrawn,
  and withdrawing or restoring an inspection likewise stays
  named with its reason, actor and date in that same history,
  and restoring an inspection over a standing duplicate is
  refused so it is not counted twice; restoring a scaffold
  whose standing inspection is dated outside its site's life
  is refused naming the site and the date, so the inspection
  does not revive with the scaffold. Scaffolds export as CSV
  (`/scaffolds.csv`) with status in service / due today /
  overdue / do not use / never inspected / withdrawn. A next
  due date past the last showable date is named
  "after 9999-12-31". Printable tag cards
  (`/scaffold-tags`, and `/scaffolds/<id>/tag` for one
  scaffold) put the same status at the access point — IN
  SERVICE, INSPECTION DUE TODAY, INSPECTION OVERDUE, DO NOT
  USE, NOT YET INSPECTED, or WITHDRAWN — with the competent
  person, last standing inspection and next due date, and
  the in-service share of live tags; a withdrawn scaffold is
  named, never shown as a usable tag, and no card replaces
  the before-shift inspection. Tag cards export as CSV
  (`/scaffold-tags.csv`) with status, card wording and the
  `correction_note` column naming every correction old to
  new with its reason. The
  scaffold board (`/scaffold-board?asof=YYYY-MM-DD`, CSV at
  `/scaffold-board.csv`) reads the same register per site at a
  date you enter: live scaffolds in service / due today /
  overdue / do not use / never inspected from the latest
  standing inspection on or before that date, the oldest
  overdue by tag, and the in-service share (undefined with no
  live scaffold); withdrawn and erected-after-date scaffolds
  are counted apart, and sites with no live scaffold are named.
  The scaffold competent person board
  (`/scaffold-competent-board?asof=YYYY-MM-DD`, CSV at
  `/scaffold-competent-board.csv`) reads the same inspections
  per competent person as recorded at a date you enter: live
  inspections split pass and fail, the pass share (undefined
  with no live inspection by then), scaffolds and sites
  touched, and the latest live inspection; withdrawn and
  after-date inspections are counted apart, and no inspection
  quota or pass-rate target is assumed. A competent person
  respelled (case or spacing) is one person on the board, under
  the first recorded spelling.
