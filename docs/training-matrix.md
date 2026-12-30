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
  for that worker and topic, expiry is that training date plus
  your interval, and the cell is named current, expired or
  missing (no record is never counted current), with cell
  counts and coverage. The same live topic twice, a duplicate
  requirement ID and a blank or non-positive interval are
  refused by name. Correcting topic/interval keeps old → new
  with a reason; withdraw/restore need a reason and a withdrawn
  requirement leaves the matrix until restored. Cells export as
  CSV (`/training-matrix.csv`), one row per cell. The matrix
  board (`/matrix-board?asof=YYYY-MM-DD`) reads the same live
  topics at a date you enter, per topic: workers current,
  expired, or missing on your entered interval, with the
  coverage share in Decimal (undefined when there are no
  cells), withdrawn requirements and records trained after
  the date counted apart, and the oldest expired cell and
  next expiry named; its CSV (`/matrix-board.csv`) writes one
  row per topic with the as-of date in every row and
  formula-leading cells escaped.
