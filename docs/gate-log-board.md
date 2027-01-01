# Siteward — Gate log board

## Gate log board

This page explains the board that shows the gate movements
for a day you choose.

- **Gate log board** (`/gate-board?asof=YYYY-MM-DD`): one chosen
  day's gate movements from the same entry log — entries that
  day, departures that day, people carried in from before,
  present that day, still on site at the end of the day with
  its Decimal share (undefined when nobody was present),
  distinct people and companies (a person or company read as
  the same however its case or spacing is written), a
  per-site summary, and the movements in time order. Withdrawn entries enter no count and
  are named apart; entries after the chosen day are not
  counted. No federal rule sets a visitor log or a gate board;
  the record rests on
  [29 CFR 1926.21(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21)
  as above, and the day shown is the one you choose. Movements
  export as CSV (`/gate-board.csv?asof=YYYY-MM-DD`), one in/out
  row per entry or departure that day, then carried in, still
  on site, and withdrawn rows labelled as such, so each header
  count is the count of its labelled rows and the in/out
  movement sums are unchanged; the day is named in every row
  and formula-leading cells are escaped.
