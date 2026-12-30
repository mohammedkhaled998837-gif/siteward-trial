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
  before-shift inspection. Each inspection records its date,
  the competent person who made it, an explicit pass or fail
  (never preselected), and the findings — a fail must name
  what failed. A scaffold whose latest standing inspection
  failed is listed **do not use** until a later pass; the
  next inspection due date is the latest standing inspection
  (or the erected date, if none) plus your interval, and
  overdue and never-inspected scaffolds are named. The same
  tag twice, or the same inspection (scaffold, date,
  competent person) twice, is refused by name. Correcting the
  interval shows old -> new; withdrawing or restoring a
  scaffold or an inspection needs a reason from the screen,
  and restoring an inspection over a standing duplicate is
  refused so it is not counted twice. Scaffolds export as CSV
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
  (`/scaffold-tags.csv`) with status and card wording. The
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
  quota or pass-rate target is assumed.
