# Siteward — Equipment inspections

## Equipment inspections

This page explains the equipment register and how inspections of
each item are recorded.

- **Equipment** (`/equipment`): one register record per item —
  harness, ladder, or other kit as the manager names it — with its
  site and an inspection basis chosen per item: **before each use**
  (personal fall arrest systems are inspected prior to each use and
  defective components removed from service, 29 CFR
  [1926.502(d)(21)](https://www.osha.gov/laws-regs/standardinterpretations/2003-12-18))
  or **every N days**, where N is entered by the manager from the
  manufacturer or company rule, because ladders are inspected
  periodically by a competent person
  ([1926.1053(b)(15)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1053))
  and equipment frequently and regularly by designated competent
  persons ([1926.20(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20))
  without either rule naming a number of days; no interval is
  preselected or invented. Registering an item at a site, or
  recording an inspection dated before the site opened or after
  it closed, is refused naming the site and its opening or
  closure date. Each inspection records date, inspector,
  an explicitly chosen pass/fail, and notes; resubmitting a
  standing inspection unchanged (same item, date, inspector,
  result and notes) is refused by name, so one check is not
  counted twice, while a voided inspection does not block
  recording it again. Registering, importing, moving, or restoring
  an item at a site outside that site's life, and an inspection
  dated before the site opened or after it closed, are refused by
  name; closing a site before a standing equipment inspection is
  refused naming that inspection. Renaming a site carries its
  equipment items with it (a respelled site name on an item counts
  as that site), so the register never names a site that no longer
  exists and the renamed site's opening and closure still bind its
  inspections and assignments. The register shows the
  state and next due date (a days-basis item is not cleared on its
  due date until inspected). A failed item is **out of service**
  (1926.502(d)(21); defective ladders are tagged "Do Not Use" and
  withdrawn until repaired, 1926.1053(b)(16)): assigning it to a
  worker is refused by name while it is failed, overdue, or never
  inspected — rechecked at assignment, so a backdated form does not
  dodge a later fail — and an open assignment on an item that stops
  being cleared is flagged for recall. Assigning an item to a
  worker whose company's engagement ended before the assigned
  date is refused naming the worker, company and ended date; an
  assignment on the ended date itself stands, and returning the
  item after the end still records. Assigning an item dated
  before the worker's recorded hire date is refused naming the
  assigned date, the worker and the hire date; an assignment on
  the hire day itself stands, and a blank hire date (unknown) does
  not refuse. A backdated assignment that would overlap a standing
  custody — dated inside it, or before it while the new assignment
  is open-ended — is refused naming the item, the standing holder
  and the custody dates, so one item never has two holders on the
  same dates; assigning on the return day itself stands. A mistyped
holder or assigned date on the open assignment is correctable on the
Equipment and Ladder screens (one shared door, the same record) with
a written reason, rechecked under the assignment rules above, so
custody names the worker who really holds the item instead of a fake
return plus a fresh assignment; an identical correction, a sent
blank, and correcting after the item was returned are refused by
name. A mistyped return date or return note on the last returned
assignment is correctable the same way on both screens, old -> new
named with its reason, rechecked under the return rules and against
every other custody so the corrected interval never overlaps another
holder; an identical correction and a sent blank are refused by
name. Assigning
  an item dated
  after its site closed is refused naming the site and its
  closure date, even while the last pass still clears it; an
  assignment on the closure day itself stands. Returning an item
  dated after its site closed is refused the same way, naming
  the site and its closure date, and the assignment stays open;
  a return on the closure day itself stands. Items import from CSV
  (`item_id,kind,description,site,basis,interval_days`, encoding
  chosen, every error with its line, a duplicate item id refused,
  a dirty file **0 imported**) and the register exports to CSV with
  state, next due, last inspection, current assignee and a
  `correction_note` column naming every correction old -> new with
  its reason. A
  misspelled inspector name is corrected with a reason from the
  register, the old spelling staying named in the history while
  the result and next due stand; a mistyped inspection date is
  corrected the same way, old -> new named and next due moving
  with it, still not in the future or outside the site's life, at
  the Equipment and Ladders doors alike; a result typed pass
  when the item failed (or the reverse) and mistyped notes are
  corrected the same way, old -> new named, a sent blank result
  refused and a ladder corrected to fail still needing its
  defect notes, so a failed item stops standing cleared; a ladder
  fail recorded or corrected to on this register likewise needs
  its defect named in notes, the same refusal as the Ladder
  screen, so no do-not-use ladder stands with no defect named
  for repair, and correcting an item's kind to ladder over a
  standing blank-notes fail, or restoring a void blank-notes
  fail onto an item now kind ladder at either door, is refused
  the same way until the defect is named on that inspection;
  correcting to the same
  inspector respelled on the same date is refused naming the
  standing spelling and writes no history; correcting the
  inspector into another standing inspection of the same item, date,
  result and notes is refused naming the item, so one check is not
  counted twice. A wrong
  inspection is voided with a reason (history stays visible) and
  a voided inspection is restored with a reason if the void itself
  was wrong (restoring one on a retired item is refused naming
  the item and its retirement until the item is restored, so no
  live inspection stands on a retired item, and restoring one
  beside an identical standing inspection — voided, re-recorded,
  then restored — is refused naming that inspection, so one check
  is not counted twice), the
  kind, description, basis, and site are corrected with a reason from a form prefilled with the current kind, description, basis, interval, and site, so a mistyped kind or description is fixed on the register and its CSV export with the old words named in the history, resubmitting the form with the recorded values unchanged is refused by name and writes no correction history, correcting a retired item is refused naming the retirement and its reason until the item is restored, and moving an item to another site keeps its next due date following the equipment (the correction, its date
  and its reason stay named in the item's history on the register,
  and a shorter corrected interval can make the item overdue at
  once, named on Today until a passing inspection is recorded),
  and an item is retired and
  restored with a reason, all from the screen. The **equipment
  board** (`/equipment-board?asof=YYYY-MM-DD`) reads the same
  register per site at a date the manager enters: live items
  cleared, overdue, due before next use, out of service, and never
  inspected on the basis entered for each item, the cleared share
  (`undefined` when a site has no live item), items still assigned
  out and recalls, and the oldest overdue item by name; retired
  items are counted apart and inspections after the entered date
  enter no count. Board CSV
  (`/equipment-board.csv?asof=YYYY-MM-DD`) writes one row per site
  with the as-of date in every row; a site name respelled in case
  or spacing on an item is the same site, counted once under the
  first recorded spelling. The **Equipment kind
  board** (`/equipment-kind-board?asof=YYYY-MM-DD`) reads the
  same register per kind as recorded at the date you enter:
  live items cleared, overdue, due before next use, out of
  service, and never inspected on the basis entered for each
  item, the cleared share (`undefined` when a kind has no
  live item), sites and inspectors touched, items still
  assigned out and recalls, the latest standing inspection,
  and the oldest overdue item by name; retired items are
  counted apart, inspections after the entered date enter no
  count, no kind quota or share target is assumed, and board
  CSV (`/equipment-kind-board.csv?asof=YYYY-MM-DD`) writes
  one row per kind with the date in every row; a kind, site, or
  inspector respelled with different case or spacing counts
  once, under the first spelling recorded. The
  **Custody board**
  (`/custody-board?asof=YYYY-MM-DD`) reads the same assignments
  per worker at a date the manager enters: assignments started by
  then, held then (returned after the date was still held then),
  returned by then and the returned share (`undefined` when none
  started), the sites of the held items, and the longest-held
  item with its days held; assignments starting after the date
  enter no count and no holding period is assumed; a held
  item's site respelled with different case or spacing counts
  once in the worker's held-item sites. Board CSV
  (`/custody-board.csv?asof=YYYY-MM-DD`) writes one row per
  employee with the as-of date in every row.
  The **Inspector board**
  (`/inspector-board?asof=YYYY-MM-DD`) reads the same
  inspections per inspector as recorded at a date the manager
  enters: live inspections by then split pass and fail, the
  pass share (`undefined` when none are live by then), items
  touched, sites covered, and the latest live inspection
  named; voided inspections and inspections after the date
  enter no live count and no inspection quota or pass-rate
  target is assumed. Board CSV
  (`/inspector-board.csv?asof=YYYY-MM-DD`) writes one row per
  inspector with the as-of date in every row. An inspector
  respelled with different case or spacing is the same
  inspector and keeps one row under the first spelling
  recorded.
