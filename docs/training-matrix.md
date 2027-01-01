# Siteward — Training matrix

## Training matrix

This page explains how you declare the training topics your
site requires and how often each one must be refreshed.

- **Training matrix** (`/training-matrix`): declare each required
  topic with the refresher interval in days **you enter**, its
  basis and who decided it; nothing is preselected.
  [29 CFR 1926.21(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21)
  requires instruction in recognising and avoiding unsafe
  conditions but sets no universal refresher interval, and
  topic-specific periods (crane, forklift, respirator) stay on
  the Training page — so the interval here is yours, never an
  OSHA expiry. The matrix is every worker by every live
  requirement: a cell takes the latest active training record
  for that worker and topic, expiry is the earlier of that
  training date plus your interval and the record's card/OSHA
  expiry date (owner-review and trigger dates do not cap it),
  and the cell is named current, expired or
  missing (no record is never counted current), with cell
  counts and coverage. The same live topic twice, a duplicate
  requirement ID and a blank or non-positive interval are
  refused by name. Correcting topic/interval/basis keeps every
  correction old → new with its reason on the screen, a later
  correction never erasing an earlier one; a correction
  submitted with the values the requirement already stands at
  is refused by name and writes no history. Withdraw/restore
  need a reason and a withdrawn requirement leaves the matrix
  until restored; restoring one whose topic already has a live
  requirement is refused naming that requirement, so a cell is
  never counted twice. Each withdraw and restore stays named with
  its reason and date in the requirement history, so a restored
  requirement never reads as if it was never withdrawn. Cells
  export as CSV (`/training-matrix.csv`),
  one row per cell, with the correction history in a
  `correction_note` column. The matrix
  board (`/matrix-board?asof=YYYY-MM-DD`) reads the same live
  topics at a date you enter, per topic: workers current,
  expired, or missing on the same earlier-of expiry, with the
  coverage share in Decimal (undefined when there are no
  cells), withdrawn requirements and records trained after
  the date counted apart, and the oldest expired cell and
  next expiry named; its CSV (`/matrix-board.csv`) writes one
  row per topic with the as-of date in every row and
  formula-leading cells escaped.
