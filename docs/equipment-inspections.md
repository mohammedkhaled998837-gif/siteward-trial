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
  preselected or invented. Each inspection records date, inspector,
  an explicitly chosen pass/fail, and notes. The register shows the
  state and next due date (a days-basis item is not cleared on its
  due date until inspected). A failed item is **out of service**
  (1926.502(d)(21); defective ladders are tagged "Do Not Use" and
  withdrawn until repaired, 1926.1053(b)(16)): assigning it to a
  worker is refused by name while it is failed, overdue, or never
  inspected — rechecked at assignment, so a backdated form does not
  dodge a later fail — and an open assignment on an item that stops
  being cleared is flagged for recall. Items import from CSV
  (`item_id,kind,description,site,basis,interval_days`, encoding
  chosen, every error with its line, a duplicate item id refused,
  a dirty file **0 imported**) and the register exports to CSV with
  state, next due, last inspection and current assignee. A wrong
  inspection is voided with a reason (history stays visible) and
  a voided inspection is restored with a reason if the void itself
  was wrong, the
  basis/site is corrected with a reason, and an item is retired and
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
  with the as-of date in every row. The **Equipment kind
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
  one row per kind with the date in every row. The
  **Custody board**
  (`/custody-board?asof=YYYY-MM-DD`) reads the same assignments
  per worker at a date the manager enters: assignments started by
  then, held then (returned after the date was still held then),
  returned by then and the returned share (`undefined` when none
  started), the sites of the held items, and the longest-held
  item with its days held; assignments starting after the date
  enter no count and no holding period is assumed. Board CSV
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
  inspector with the as-of date in every row.
