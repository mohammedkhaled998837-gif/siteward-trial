# Siteward — Visitor board

## Visitor board

This page explains the board that shows who is on site now
and who is overdue to leave.

- **Visitor board** (`/visitor-board`): the same entry log read
  as a board at an as-of moment you enter — overdue on site
  first (most minutes overdue, host to call), then on site
  (soonest expected departure first), departed, not yet
  entered and withdrawn, with a per-site summary (on site,
  overdue, distinct hosts and companies — a host or company
  respelled with different spacing or case counts once) and the overdue share
  of those on site, undefined when nobody is on site. Overdue
  is measured against the expected departure entered for each
  visit, never a hidden clock or an assumed visit length, and
  an entry signed out after the as-of moment still counts as
  on site then, so the board answers who was on site at that
  moment. No federal rule sets a visitor log;
  [29 CFR 1926.21(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21)
  is the instruction duty the gate log is built on, as on the
  Visitors & contractors screen. Without an as-of moment the
  board lists who is not signed out. The board exports as CSV
  (`/visitor-board.csv`) with the as-of moment named in every
  row; its minutes overdue count only overdue-on-site entries
  and its minutes left only on-site entries, 0 for every other
  state, so a visitor who left early never exports as overdue.
