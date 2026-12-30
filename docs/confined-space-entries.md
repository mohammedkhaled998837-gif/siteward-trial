# Siteward — Confined-space entries

## Confined-space entries

This page explains how Siteward logs entries into confined spaces
and the checks recorded with each entry.

- **Confined-space entries** (`/confined-entries`): the entry log
  completing a confined-space permit already issued on the Permits
  screen — not a second permit register. Construction entry is
  [29 CFR 1926 Subpart AA](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1204):
  the attendant stays outside for the duration (1926.1204(f)), the
  entry supervisor signs before entry and the permit duration may
  not exceed the time required for the task
  ([1926.1205](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1205)),
  and the permit names entrants, attendant, entry supervisor,
  rescue services and atmospheric test results with tester names
  and times
  ([1926.1206](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206)).
  Each entry records entrants by name, attendant, entry
  supervisor, entry time, rescue services, and atmospheric
  readings against limits the manager enters for each reading —
  the program holds no atmospheric limit of its own and
  preselects none. A reading beyond its entered limit refuses
  the entry by name and nobody is recorded inside; the attendant
  listed as an entrant is refused; an unknown permit, a
  non-confined permit, or a finished permit is refused by name.
  An entrant already inside on an open entry, or an entry time
  outside the permit window, is refused by name, and restoring or
  reopening an entry over a live re-entry is refused, so nobody
  is counted inside twice.
  Exit is recorded with its time and who recorded it; reopening
  an exit and withdrawing or restoring a mistaken entry need a
  reason from the screen. Entries export as CSV
  (`/confined-entries.csv`), one row per reading.

- **Confined-space entry board** (`/confined-board`): the same
  entry log grouped for the day — inside now, open past permit
  end, closed, withdrawn — with people inside counted once per
  named entrant, attendants on duty and spaces occupied. The
  board claims no duration of its own: an entry still open past
  the permit window the issuer entered (1926.1205, duration may
  not exceed the time required for the task) is flagged by name
  with the days past and never auto-exited; record the exit on
  the entry screen and the board moves. The board exports as
  CSV (`/confined-board.csv`), one row per entry.
- **Attendant board** (`/attendant-board?asof=YYYY-MM-DD`) reads
  the same entries per attendant as recorded at the date you
  enter: live entries split inside now, open past permit end,
  and closed against the entered permit window, the closed
  share (undefined for an attendant with no live entry by
  then), spaces, sites, supervisors and entrants touched, the
  latest live entry, and the oldest open one; no attendant
  quota or closed-rate target is assumed. The board exports as
  CSV (`/attendant-board.csv?asof=YYYY-MM-DD`), one row per
  attendant with the date in every row and formula-leading
  cells escaped.
- **Exit recorder board** (`/exit-recorder-board?asof=YYYY-MM-DD`)
  reads the same entries per exit recorder as recorded at the
  date you enter: live exits split within the entered permit
  window and after permit end, the within-window share
  (undefined for a recorder with no live exit by then), spaces,
  sites, attendants, supervisors and entrants touched, and the
  latest live exit; no recorder quota or within-window target
  is assumed, withdrawn exits and exits after the date count
  apart, and board CSV (`/exit-recorder-board.csv`) writes one
  row per recorder with the as-of date in every row and
  formula-leading cells escaped.
- **Entry supervisor board**
  (`/entry-supervisor-board?asof=YYYY-MM-DD`) reads the same
  entries per entry supervisor as recorded at the date you
  enter: live entries split inside now, open past permit end,
  and closed against the entered permit window, the closed
  share (undefined for a supervisor with no live entry by
  then), spaces, sites, attendants, entrants and rescue
  services touched, the latest live entry, and the oldest open
  one; the entry supervisor signs before entry
  ([1926.1205](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1205))
  and no supervisor quota or closed-rate target is assumed.
  The board exports as CSV
  (`/entry-supervisor-board.csv?asof=YYYY-MM-DD`), one row per
  entry supervisor with the date in every row and formula-leading
  cells escaped.
- **Readings board** (`/readings-board`): the same atmospheric
  readings per substance at a date you enter — readings tested
  by then on live entries, entries covered, at_least/at_most
  counts, share of counted readings, the smallest margin to
  the limit entered for each reading (the program holds no
  atmospheric limit of its own,
  [1926.1206](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206)),
  and the latest reading named; readings on withdrawn entries
  and tested after the date are named apart. The board exports
  as CSV (`/readings-board.csv`), one row per substance.
  The **Air tester board** (`/air-tester-board?asof=YYYY-MM-DD`)
  reads the same readings per air tester as recorded at the
  date you enter: live readings split at_least/at_most, the
  share of live readings (undefined for a tester with no live
  reading), entries and substances touched, the smallest
  margin, and the latest live reading; readings tested after
  the date and on withdrawn entries count apart, and no
  tester quota or share target is assumed. Board CSV
  (`/air-tester-board.csv`) writes one row per air tester
  with the as-of date in every row.
