# Siteward — Ladder register

## Ladder register

This page explains the screen that lists each ladder and
whether it is cleared, due for inspection, or not to be used.

- **Ladders** (`/ladders`): the ladders on the equipment register
  on their own screen — live, cleared, do not use, inspection
  due and retired counts with the cleared share (`undefined`
  when there is no live ladder), sorted do not use first, then
  due, then cleared. Ladders are inspected periodically by a
  competent person
  ([1926.1053(b)(15)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1053)),
  which names no number of days, so the period is entered per
  ladder (or before each use, chosen explicitly); a defective
  ladder is tagged "Do Not Use" and withdrawn until repaired
  (1926.1053(b)(16)), so a fail recorded here or on the Equipment
  register (the same record) must name the defect, and a ladder
  assigned while it stops being cleared is
  flagged for recall. Register a ladder, record its inspection,
  and void or restore a wrong inspection with a reason, and
  correct a misspelled inspector name with a reason (the old
  name stays named and the result and due date stand), all
  from this screen; the records are the same equipment records
  (kind `ladder`), never a second register counting the same
  ladder twice. The **Ladder board** (`/ladder-board?asof=`)
  reads the same register per site at the date you enter —
  cleared, overdue, due before use, do not use, and never
  inspected by the period entered for each ladder, the cleared
  share (`undefined` when no live ladder), the oldest overdue
  named, assigned-but-not-cleared counted as recall, retired
  apart, and inspections after the date entering no count —
  with a CSV row per site naming the date. A site respelled
  with different case or spacing on a ladder is the same board
  row, never two splitting its ladders. The ladder CSV
  export carries one row per
  ladder with state, next due, last inspection and assignee. Correcting a ladder's description with a written reason names the old description and reason on this screen and in the ladder CSV `correction_note` column; a blank description is refused and the due date stands.
Registering a ladder at a site, or recording its inspection, dated before that site opened or after it closed is refused naming the site and the date, and closing a site before a standing ladder inspection is refused naming it. Restoring a void ladder inspection dated before its site opened or after it closed is likewise refused naming the site and that date, and the inspection stays void. Restoring a void ladder inspection beside its identical standing copy is refused naming the ladder, date and inspector, so one check is never counted twice. Restoring a void ladder inspection onto its retired ladder is refused naming the ladder and the retirement reason until the ladder itself is restored, so no live inspection stands on a retired ladder.
