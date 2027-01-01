# Siteward — Incident follow-ups

## Incident follow-ups

This page explains how Siteward tracks the work still to
be done after an incident, item by item.

- **Incident follow-ups** (`/incident-followups`): what still has
  to happen after an incident, item by item — witness statements,
  root-cause review, insurer notification, retraining — each with
  the named owner and due date **you enter** from your own plan,
  and an open/done status you choose; nothing is preselected.
  OSHA incident-investigation guidance is at
  https://www.osha.gov/incident-investigation ; it sets no
  federal follow-up deadline, so the due dates are yours. An item
  is done only with a done date, who did it and an evidence note
  saying what proves it; an open item carrying done fields is
  refused, and a due date before the incident itself is refused
  by name at entry and at correction — there was nothing to
  follow up yet. Editing the incident to a later date that would
  leave a live item due or done before it is likewise refused,
  naming each item; correct the item or the incident date. The
  same edit is refused naming a corrective action linked to the
  incident that is due, or was closed, before the new incident
  date -- an action cannot be due or close before the incident
  it answers; due or closed on the incident day itself stands. A
  withdrawn item due or done before a since-corrected incident
  date is likewise not restored, the refusal naming the item
  and both dates, until the incident date is corrected back. A done date is work that happened at the incident's site: recording, completing or restoring an item done before that site opened or after it closed is refused naming the site and that date, and closing a site before a standing done date is refused naming it; the due date is planned and binds nothing. Overdue open items are named against today with the
  days past due, due-today items are named, an overdue or
  due-today open item also stays named on the Today page with
  its owner until it is completed with evidence, and the
  list counts
  live/open/done/overdue with a done percent (undefined when
  there are no live items). The same follow-up ID twice or the
  same live item twice on one incident is refused by name — a
  case or spacing variant of the item text is the same item —
  and a
  privacy case is never named. Complete, reopen, correct and
  withdraw/restore all work from the screen with a reason; a
  withdrawn item is neither corrected nor reopened until it is
  restored, the refusal naming the withdrawal reason; reopening
  a done item dated after its site closed is likewise refused
  naming the site and the closure date, so no item stands open
  at a closed site, while reopening on the closure day itself
  stands; and an
  item is not restored while its incident stays withdrawn —
  restore the incident first, the item stays withdrawn, and no
  new item is added to a withdrawn incident, the refusal
  naming the case; a
  misspelled doer name on a done item is corrected from the item
  screen the same way, with the completion, done date and
  evidence standing and the old name kept named; a correction
  sent with every recorded value unchanged is refused by name
  and writes no history, and
  items export as CSV (`/incident-followups.csv`) with state,
  evidence and the correction history (`correction_note`, every
  correction old -> new with its reason) per row. Beside the counts the screen shows the
  median completion (`median_completion_days`, last CSV column
  on every row): the middle number of days from the incident
  date to the done date of the live done items, or the mean of
  the two middle numbers for an even count — NIST/SEMATECH
  e-Handbook of Statistical Methods, section 1.3.5.1,
  https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm
  — open and withdrawn items are outside it, no live done item
  is undefined, never 0, and no typical completion time is set
  against it.
- **Follow-up board** (`/followup-board`): the same register per
  site at an as-of date you enter — live items on incidents dated
  by then, open overdue / due today / upcoming against the due
  dates entered on them, done with evidence by then (an item done
  after the entered date reads open then), the done share
  (undefined when a site has no live item), and the oldest
  overdue item by ID; withdrawn items and items on incidents
  dated after the entered date count apart, a privacy case is
  never named, and the board exports as CSV
  (`/followup-board.csv`) with the as-of date in every row.
- **Follow-up doer board** (`/followup-doer-board`): the same
  register per doer as recorded at an as-of date you enter —
  done items by then split on time and late against the due
  dates entered on them, the on-time share (undefined for a
  doer with no live done item), sites, incidents and owners
  covered, and the latest live done item by follow-up ID;
  withdrawn items and items done after the entered date count
  apart, a privacy case is never named, no doer quota or
  on-time target is assumed, and the board exports as CSV
  (`/followup-doer-board.csv`) with the as-of date in every row.
  A doer, site or owner recorded again with different spacing or
  case is the same one and counts once, under the first spelling
  recorded.

A case with a live follow-up cannot be withdrawn: withdraw the
item on its own screen first, so the case and its follow-up stay
linked; the refusal names the case and the item.
