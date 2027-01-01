# Siteward — Induction board

## Induction board

This page explains the board that shows visitor inductions
still pending, expired or in date.

- **Induction board** (`/induction-board`): the same visitor
  induction records read as a board at a date you enter —
  pending acknowledgement first (days waiting, host to chase),
  then expired against the validity in days entered for each
  visitor, expires today, in date, and withdrawn, with a
  per-site summary (live, pending, expired, expires today,
  in date) and the in-date share of live records, undefined
  when there are none.
  Enter an expiring-within window in days and the board names
  the in-date records expiring inside it; no validity period or
  window is assumed or preselected. No federal rule sets a
  visitor induction form or a validity period;
  [29 CFR 1926.21(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21)
  is the instruction duty the induction records are built on,
  as on the Visitor inductions screen. Without an as-of date
  the board lists who is still pending acknowledgement. The
  board exports as CSV (`/induction-board.csv`) with the as-of
  date and window named in every row; its days pending, days
  expired and days left each count only their own state, 0 for
  every other state, so a pending or withdrawn record never
  exports as expired or in date. The **Inductor board**
  (`/inductor-board?asof=YYYY-MM-DD`) reads the same records
  per inductor as recorded at the date you enter: live
  inductions split pending acknowledgement, expired, expires
  today, and in date, the in-date share (undefined for an
  inductor with no live induction by then), visitors, sites
  and hosts touched (one inductor, visitor or host counted
  once however the name is spelled), the latest live induction, and the
  oldest pending one; withdrawn records and records after
  the entered date are counted apart, and the board CSV
  (`/inductor-board.csv?asof=YYYY-MM-DD`) writes one row per
  inductor with the date in every row and formula-leading
  cells escaped. An inductor typed with different case or
  spacing is the same inductor, counted once under the first
  spelling recorded.
  The **Organisation board**
  (`/organisation-board?asof=YYYY-MM-DD`) reads the same
  records per organisation as recorded at the date you
  enter: live inductions split pending acknowledgement,
  expired, expires today, and in date, escorted and
  unescorted as chosen, the in-date share (undefined for an
  organisation with no live induction by then), visitors,
  sites, hosts and inductors touched, the latest live
  induction, and the oldest pending one; records after the
  entered date and withdrawn records are counted apart, no
  organisation quota or share target is assumed, and the
  board CSV (`/organisation-board.csv?asof=YYYY-MM-DD`)
  writes one row per organisation with the date in every
  row and formula-leading cells escaped. An organisation
  typed with different case or spacing is the same
  organisation, counted once under the first spelling
  recorded.
