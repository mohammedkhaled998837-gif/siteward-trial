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
  refused. Overdue open items are named against today with the
  days past due, due-today items are named, and the list counts
  live/open/done/overdue with a done percent (undefined when
  there are no live items). The same follow-up ID twice or the
  same live item twice on one incident is refused by name, and a
  privacy case is never named. Complete, reopen, correct and
  withdraw/restore all work from the screen with a reason, and
  items export as CSV (`/incident-followups.csv`) with state and
  evidence per row. Beside the counts the screen shows the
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
