# Siteward — Hot-work fire watch

## Hot-work fire watch

This page explains how Siteward records the fire watch
kept after hot work ends.

- **Fire watch** (`/fire-watch`): one log per hot-work permit,
  completing the permits register — the named watcher, the moment
  work ended, and the watch minutes after work **you enter for
  that permit**; nothing is preselected. Watch-until is computed
  (work ended + your minutes), and the watch is signed off by
  name at or after that moment; signing off early is refused
  naming the until moment. [29 CFR 1926.352](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352)
  requires a fire watch for a sufficient period after hot work
  where fire might develop and sets no number of minutes, so the
  period is yours to adopt — the general-industry period is not
  assumed. A log for a permit that is not hot work, an unknown
  permit, an empty watcher or empty minutes are refused by name
  and nothing is stored; one standing log per permit, so a watch
  is never counted twice, and restoring a withdrawn log over a
  standing one is refused the same way. Enter an as-of moment and
  the screen lists **overdue watches** — standing logs past their
  until moment with no sign-off, minutes overdue and the watcher
  to call — never from a hidden clock; due exactly is not
  overdue. Correcting the watcher, work end or minutes, and
  withdrawing or restoring a mistaken log, need a reason from the
  screen, old -> new kept on the record. A hot-work permit whose
  standing log is incomplete cannot close: closure names the
  watcher and until moment until the watch is signed off.
  During the watch the watcher records timed checks on the log:
  checked at, by whom, and an explicit result — clear or
  smoke_or_fire, nothing preselected — with a note required for
  an alarm saying what was seen. The screen counts standing
  checks by result and names the last check and its minutes
  after work ended; a check before work ended, a duplicate
  moment and checker, or a check after sign-off is refused by
  name. Sign-off is refused while the latest standing check
  found smoke or fire, until a later clear check is recorded
  or that check is withdrawn with a reason; checks are
  corrected, withdrawn and restored from the screen with a
  reason, old -> new kept. Export (`/fire-watch/<id>/checks.csv`)
  writes one row per check.
  Export (`/fire-watch.csv`) writes one row per log with
  watch-until and status watching / completed / withdrawn.
  The **Fire-watch board** (`/fire-watch-board?as_of=YYYY-MM-DDTHH:MM`)
  reads the same register per site at a moment you enter:
  standing watches watching, overdue, and completed by then,
  the completed share (undefined, never zero, with no standing
  watch), standing checks by result, and the oldest overdue
  watch named with its watcher. Withdrawn watches and watches
  whose work ends after the moment are counted apart, and a
  site with no watch by then is named. The board sets no watch
  period and assumes no clock; the minutes are the entered
  ones under [29 CFR 1926.352](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352).
  Board CSV (`/fire-watch-board.csv?as_of=YYYY-MM-DDTHH:MM`)
  writes one row per site with the as-of moment named. A watch-until past the last enterable moment is named "after 9999-12-31 23:59", never an error page.
  The **Fire-watch checker board**
  (`/fire-watch-checker-board?as_of=YYYY-MM-DDTHH:MM`) reads
  the same timed checks per checker as recorded: live checks
  by the moment you enter split clear and smoke_or_fire, the
  clear share (undefined with no live check), watches and
  sites touched, and the latest live check named; checks
  after the moment, withdrawn checks, and checks on
  withdrawn watches are counted apart, and no check quota or
  clear-rate target is assumed under
  [29 CFR 1926.352](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352).
  Board CSV (`/fire-watch-checker-board.csv?as_of=YYYY-MM-DDTHH:MM`)
  writes one row per checker with the as-of moment named.
  The **Watcher board** (`/watcher-board?as_of=YYYY-MM-DDTHH:MM`)
  reads the same watches per watcher as recorded: live watches
  by the moment you enter split completed by then, still
  watching, and overdue past the entered watch-until with no
  sign-off, the completed share (undefined with no live watch),
  sites, permits and sign-off names touched, the latest live
  watch, and the oldest overdue watch named; withdrawn watches
  and watches whose work ends after the moment count apart, and
  no watcher quota or completed-rate target is assumed under
  [29 CFR 1926.352](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352).
  Board CSV (`/watcher-board.csv?as_of=YYYY-MM-DDTHH:MM`)
  writes one row per watcher with the as-of moment named and
  formula-leading cells escaped.
