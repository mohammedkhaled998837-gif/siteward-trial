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
  the entry by name and nobody is recorded inside, and so does a
  negative measured value or a negative entered limit (the stray
  minus in -19.5 for 19.5 would otherwise clear 5.0% oxygen,
  because 5.0 is not below -19.5; zero stands, as 0 ppm and a 0
  at_most limit are real readings), and so does a
  reading tested after the entered-at time, naming the substance
  and both moments: the test results on the permit are tested
  before entry, so a test recorded after the entrants went in
  does not clear the entry, while one tested in the entry minute
  itself stands, and so does a reading tested before the permit's
  site opened or after it closed, naming the site and its opening
  or closure date — a test from outside the site's life cannot
  clear entrants, restoring a withdrawn entry rechecks its
  readings' tested days the same way, and correcting the site's
  opening past a standing reading's tested day is refused naming
  that reading; the attendant
  listed as an entrant is refused however the name is spelled
  (case or spacing variants are the same person, for the attendant,
  a twice-listed entrant, and an entrant already inside); an unknown permit, a
  non-confined permit, a draft permit (never issued, so it
  authorizes nobody inside), a suspended permit (issued, then
  its operations stopped, so it authorizes nobody inside), or
  a finished permit is refused by name.
  The permit ID is found by identity, so typing it with different
  case or spacing still hangs the entry off the standing permit.
  An entrant already inside on another entry over the same
  minutes, or an entry time outside the permit window, is refused
  by name. An entry is the interval from its entry time to its
  exit, open-ended while no exit is recorded, so a backdated log
  typed in after the standing entry's exit was recorded is still
  refused naming that entry and its interval, while entering in
  the exit minute itself stands and a withdrawn entry blocks
  nothing. The two roles are also cross-checked over the same
  minutes: an attendant who is recorded inside another entry, and
  an entrant who is the attendant on another entry, are each
  refused naming the person, the other entry and its interval, at
  recording; at an attendant change on an open entry, and when
  restoring or reopening, the attendant is cross-checked against
  entries still open — the attendant stays outside, so nobody
  is recorded inside and on duty outside at once, and no entry
  is left with
  nobody outside. Attending more than one entry is not refused.
  Resubmitting an
  entry identical to a live one under a new entry ID is refused
  naming the recorded entry, so the same entry is never counted
  twice, while a withdrawn entry does not block re-recording.
  Restoring a withdrawn entry beside a live identical copy is
  refused naming the standing entry for the same reason.
  Restoring a withdrawn entry entered or exited outside its
  site's life is refused naming the site and its opening or
  closure date, and the entry stays withdrawn.
  Restoring or
  reopening an entry over another standing entry holding the same
  person inside over the same minutes is refused naming that
  entry, so nobody is counted inside twice. Reopening an exit,
  or restoring a
  withdrawn entry that still has no exit, after its permit has
  finished or been suspended is refused naming the permit, the
  entry and the permit state, so nobody is put back inside under
  a permit that does not stand issued; after the permit window
  has ended it is likewise refused naming the permit, the entry
  and the permit end, so nobody is put back inside outside the
  permit window, while a window ending today still stands.
  The permit itself cannot be closed or cancelled while an entry
  on it still shows entrants inside with no exit recorded; the
  refusal names the permit, the entry and who is still inside.
  Nor can it finish at a moment before a recorded exit: closing
  or cancelling earlier than the exit time is refused naming the
  permit, the entry, the entrants and both moments, while
  finishing in the exit minute itself stands.
  Exit is recorded with its time and who recorded it; reopening
  an exit and withdrawing or restoring a mistaken entry need a
  reason from the screen. Every reopen reason stays named in the
  entry history on the entry screen, so reopening twice keeps
  both reasons, and every withdraw and restore reason stays
  named there too, so a restored entry never reads as never
  withdrawn. Entries export as CSV
  (`/confined-entries.csv`), one row per reading, and the board
  CSV carries the same `correction_note` column: every attendant
  and entry supervisor correction named old to new with its
  reason, so a corrected name never reads as first recorded.

- **Confined-space entry board** (`/confined-board`): the same
  entry log grouped for the day — inside now, open past permit
  end, closed, withdrawn — with people inside counted once per
  named entrant, attendants on duty and spaces occupied — a name
  or space respelled with different case or spacing is the same
  attendant and the same space, counted once. The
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
  cells escaped. An attendant or supervisor respelled (case or
  spacing) is one person on these boards, counted once.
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
  formula-leading cells escaped. A recorder, space, attendant,
  supervisor or entrant respelled (case or spacing) is counted
  once on this board.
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
  with the as-of date in every row. On both boards a tester or
  substance respelled with different case or spacing is the
  same tester or substance, counted once under the first
  recorded spelling.
The attendant on an open entry can be changed from the entry screen with a written reason; the new attendant is named on Today and the change stays in the entry history. Changing to the attendant already recorded is refused by name and writes no history line.

A misspelled attendant name on a closed entry is corrected from the entry screen with a written reason; the exit, entrants and closed status stand and the old name stays in the entry history. The corrected name is cross-checked over the entry's recorded minutes, as at recording: correcting it to a person recorded inside another entry over those minutes is refused naming that entry, while a person who entered another space in this entry's exit minute itself stands.

A misspelled entry supervisor name is corrected from the entry screen with a written reason; the entrants, attendant, times and status stand and the old name stays in the entry history.

An entry or exit dated before its site opened or after it closed is refused by name, even inside the permit window; closing a site at a date that would strand a recorded entry or exit is refused naming it.
