# Siteward — Lockout/tagout register

## Lockout/tagout register

This page explains how Siteward records each lock and tag
applied to isolate equipment during work.

- **Lockout/tagout** (`/loto`): one entry per lock or tag —
  lock/tag ID, site, equipment, the energy source and isolation
  point **as you enter them**, the device (lock, tag, or lock
  and tag, chosen, never assumed), who applied it (the
  authorized employee) and when, and the work task.
  [29 CFR 1926.417](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.417)
  requires controls to be deactivated during work to be tagged,
  deenergized equipment or circuits to be rendered inoperative
  with tags at all points where they can be energized, and tags
  to identify plainly the equipment or circuits being worked
  on. [29 CFR 1910.147](https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.147)
  is the general-industry control of hazardous energy standard
  for servicing and maintenance and defines the authorized
  employee; it is cited for that definition, not as a
  construction rule. Neither sets a register form or a lock
  duration, so the program invents none and no energy source is
  preselected. The same lock/tag ID twice, or the same person
  with a second lock on the same equipment, energy source
  and isolation point over overlapping minutes, is refused by
  name — respelling any of them with different whitespace or
  case is still the same lock, and a backdated lock typed in
  after the first was released still overlaps the minutes the
  first stood, so creating, restoring or reopening it is
  refused naming the standing lock and its interval; touching
  endpoints (release 12:00, apply 12:00) stand, a withdrawn
  lock blocks nothing, and different people may each lock the
  same equipment. A still-locked entry can be transferred at shift
  handover to the incoming holder with the transfer moment
  and a reason; the lock stays still locked, its age still
  runs from when it was applied, and the handover is named
  on the record. A later transfer or a release dated before
  that standing handover is refused naming both moments, so
  the holder never receives the lock after it was handed on
  or released; the handover moment itself stands. Release
  records who removed it
  and when — a release by someone other than the person who
  applied it is named as such on the record. The still-locked
  list is computed at an as-of moment you enter, with each
  lock's age in minutes and who applied it, never from a hidden
  clock. Reopening a release and withdrawing or restoring a
  mistaken entry need a reason from the screen, and each
  withdraw and restore stays named with its reason and actor
  in the entry history, so a restored entry never reads as
  never withdrawn. Restoring an entry applied outside its
  site's life (for example after the site closed) is refused
  naming the site and the closure date, and the entry stays
  withdrawn. A transfer or release dated outside the site's
  life is refused the same way — the holder and the release
  stand as recorded — restoring a released entry whose
  release falls after closure is refused too, and closing a
  site before a recorded release is refused naming it;
  restoring a transferred entry whose handover falls after
  closure is refused the same way, and closing a site before
  a standing transfer is refused naming that transfer.
  Reopening a release dated after the site closed is refused
  naming the site and the closure date, so no lock stands
  still locked at a closed site; reopening on the closure
  day itself stands. Entries export
  as CSV (`/loto.csv`) with status still locked / released /
  withdrawn, a `correction_note` column naming every
  transfer and correction old -> new with its reason, so a
  corrected name never reads as first recorded, and a
  `withdraw_reason` column naming the standing withdrawal. The **lockout/tagout board** (`/loto-board`) reads
  the same register per site at a moment the manager enters:
  still locked, released by then, withdrawn counted apart,
  entries applied after the moment in no count, the oldest
  still-locked lock named with its age in minutes and who
  applied it, and the released share of live entries applied by
  then (undefined when none were, and sites with nothing still
  locked are named). No lock duration is assumed, because
  1926.417 sets none. Board CSV
  (`/loto-board.csv?as_of=YYYY-MM-DD HH:MM`) writes one row per
  site with the moment in every row and formula-leading cells
  escaped. The **lock owner board** (`/lock-owner-board`) reads
  the same register per lock owner as recorded at a moment the
  manager enters: live entries applied by then split still
  locked and released by then, the released share (undefined
  when none live by then), equipment and sites covered, and the
  oldest still-locked lock named with its age in minutes, with
  withdrawn entries and ones applied after the moment counted
  apart and no lock duration or release target assumed; board
  CSV (`/lock-owner-board.csv?as_of=YYYY-MM-DD HH:MM`) writes
  one row per lock owner with the moment in every row and
  formula-leading cells escaped. A lock owner respelled in case
  or spacing is the same owner, shown under the first recorded
  spelling, and counts once.
  The **lock releaser board**
  (`/lock-releaser-board`) reads the same register per releaser
  as recorded at a moment the manager enters: live releases by
  then split own lock and someone else's lock, the own-lock
  share (undefined when none live by then), equipment, sites,
  and lock owners touched, and the latest live release named
  with its minutes before the moment, with withdrawn entries
  and releases after the moment counted apart and no releaser
  quota, own-lock target, or lock duration assumed; board CSV
  (`/lock-releaser-board.csv?as_of=YYYY-MM-DD HH:MM`) writes
  one row per releaser with the moment in every row and
  formula-leading cells escaped. A releaser respelled in case
  or spacing is the same releaser, shown under the first
  recorded spelling, and counts once.

A released-by name written wrong is corrected from the entry
screen with a written reason; the old name and reason stay
named on the entry and the release and its times stand.
A holder or releaser name respelled with different spacing
or case is the same person: transferring a lock to its own
holder is refused, and releasing your own lock under a
respelled name raises no other-person warning.
