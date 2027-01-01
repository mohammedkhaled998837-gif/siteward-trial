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
  permit, a draft permit (never issued, so it authorized no
  hot work), an empty watcher or empty minutes are refused by name
  and nothing is stored; one standing log per permit, so a watch
  is never counted twice, and restoring a withdrawn log over a
  standing one is refused the same way. One watcher cannot keep
  watches at two sites over the same minutes: logging, correcting
  into, or restoring a watch that overlaps another standing watch
  by the same watcher (however the name is spelled) at a different
  site is refused naming the other permit, its site and its watch
  interval; adjacent areas at the same site can share a watcher,
  so a same-site overlap stands. A watch whose work ended
  before its permit's site opened or after it closed is refused
  by name on logging, correcting and restoring alike; a watch
  whose work ended before its permit starts is refused by name
  on logging and correcting alike, naming the permit, the work
  end and the start; a sign-off dated after the permit's site
  closed is refused naming the site and closure date, while
  signing off on the closure day itself stands, and restoring
  a withdrawn signed-off watch whose sign-off falls after the
  site closed is refused the same way (reopen the site with a
  reason first if the closure date is wrong), and closing
  a site before a standing watch's work end or its sign-off is
  refused naming the fire watch or the fire watch sign-off.
  Enter an as-of moment and
  the screen lists **overdue watches** — standing logs past their
  until moment with no sign-off, minutes overdue and the watcher
  to call — never from a hidden clock; due exactly is not
  overdue. Correcting the watcher, work end or minutes, and
  withdrawing or restoring a mistaken log, need a reason from the
  screen, old -> new kept on the record; each withdraw and restore
  stays named with its reason, actor and date in the record history
  and the CSV, so a restored log does not read as never withdrawn. After sign-off only
  watcher and signer spelling can be corrected that way; the
  work end, minutes and sign-off moment stand. A hot-work permit whose
  standing log is incomplete cannot close or cancel: the refusal names the
  watcher and until moment until the watch is signed off.
  A watch past its watch-until with no sign-off also stays
  named on Today with its watcher, until moment, days past,
  and latest check, even when the permit window has not
  expired yet, until it is signed off. A watch still inside its
  entered period whose latest standing check found smoke or
  fire is also named on Today, with the check moment and the
  until moment, until a later clear check stands; it is never
  named twice once it is also past watch-until.
  During the watch the watcher records timed checks on the log:
  checked at, by whom, and an explicit result — clear or
  smoke_or_fire, nothing preselected — with a note required for
  an alarm saying what was seen. The screen counts standing
  checks by result and names the last check and its minutes
  after work ended; a check before work ended, a duplicate
  moment and checker, or a check after sign-off is refused by
  name, and correcting the work end later is refused naming a
  standing check it would leave before work ended (withdraw or
  correct that check first; a check exactly at the new work end
  stands), as restoring such a check after the work end moved
  is refused naming both moments, and a check dated after the permit's site closed (or
  before it opened) is refused naming the site and closure date
  on recording, correcting and restoring alike, and restoring
  a withdrawn watch whose standing check is dated after closure
  is refused naming the check, the site and the closure date,
  while a check
  on the closure day itself stands, and closing a site before a
  standing check is refused naming the stranded fire watch
  check; respelling the checker's name (case or extra
  spaces) is still the same round, on recording, correcting
  and restoring alike; signing off before the latest standing
  check is refused naming both moments, while signing off
  exactly at that check stands. Sign-off is refused while the latest standing check
  found smoke or fire, until a later clear check is recorded
  or that check is withdrawn with a reason; checks are
  corrected, withdrawn and restored from the screen with a
  reason, old -> new kept; every withdraw and restore of a
  check stays named in its history on the screen and in the
  checks CSV, so a restored check never reads as never
  withdrawn. A correction resent with the values
  already recorded, on the log or on a check, is refused by name
  and writes no history line. Export (`/fire-watch/<id>/checks.csv`)
  writes one row per check.
  Export (`/fire-watch.csv`) writes one row per log with
  watch-until, status watching / completed / withdrawn, and a
  `correction_note` column naming every correction old -> new
  with its reason, as on the watch page.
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
  the same timed checks per checker as recorded (a checker, watch, or site name respelled with different case or spacing is the same one, never two rows): live checks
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
  reads the same watches per watcher (a watcher, site, or sign-off name respelled with different case or spacing is the same one, never two rows): live watches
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
