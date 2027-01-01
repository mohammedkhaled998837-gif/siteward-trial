# Siteward — Visitors & contractors

## Visitors & contractors

This page explains how each visit by a visitor or a
contractor is logged from entry to departure.

- **Visitors & contractors** (`/visitors`): one entry per visit —
  badge entry ID, site, person, kind (visitor or contractor,
  chosen, never assumed), company, named host, purpose/area,
  entry time, the expected departure entered for that visit, and
  site induction confirmed by a named person. No federal rule
  sets a visitor log or an induction form;
  [29 CFR 1926.21(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21)
  requires instructing employees in the recognition and
  avoidance of unsafe conditions, and this log is the manager's
  own gate record built on that duty: induction not confirmed is
  refused by name and nobody is recorded on site without it, and
  no visit length is assumed or preselected. The same entry ID
  twice, the same person already on site at any site at an
  overlapping time (a respelled name, different case or extra
  spaces, is the same person; a visit runs from entry until
  sign-out, so signing in at another site before signing out of
  the first, reopening a sign-out over a later visit elsewhere,
  or restoring an entry over a standing visit is refused naming
  the standing entry and its site, while signing in at the
  moment of sign-out elsewhere stands), or the
  identical live visit resubmitted under a new badge (even after
  sign-out) is refused by name so one person and one visit are
  never counted twice. Sign out with the departure time;
  reopening a sign-out, correcting the host or expected
  departure, and withdrawing or restoring a mistaken entry all
  need a reason from the screen, old -> new kept on the record.
  Reopening a sign-out dated after its site closed is refused
  naming the site and closure date, so nobody is put back on
  site at a closed site; reopening on the closure day stands.
  A correction resubmitted with the recorded host and expected
  departure is refused by name and writes no history line.
  Correcting the host or expected departure after sign-out keeps
  the recorded departure standing; nobody is put back on site to
  fix a spelling. The induction confirmer's name is corrected on
  the same form, old -> new with the reason named on the entry
  and in the CSV correction note; a blank confirmer is refused.
  Resending the correction with the recorded host, expected
  departure and confirmer unchanged is refused by name and writes
  no history line. A mistyped entry time is corrected on the same
  form, old -> new with the reason named on the entry and in the
  CSV correction note, and the recorded departure stands; a blank
  entry time, one dated outside the site's life or after today,
  one not before the expected departure or after the recorded
  departure, one overlapping the same person's other live visit,
  or one making the visit identical to another live visit is
  refused naming the standing record, and nothing is saved.
  A mistyped sign-out is corrected on the same form too: the
  departure time and who recorded it, old -> new with the reason
  named on the entry and in the CSV, rechecked under the sign-out
  rules (not blank, not before entry, not after today, inside
  the site's life, not overlapping the same person's other live
  visit); an entry still on site has no departure to correct.
  A mistyped visitor name is corrected on the same form, old ->
  new with the reason named on the entry and in the CSV; a blank
  name, or a corrected name overlapping that person's other live
  visit at any site, is refused naming the standing entry, and
  nothing is saved.
  A mistyped purpose or area is corrected on the same form, old
  -> new with the reason named on the entry and in the CSV, so
  the crew stops searching the wrong area; a blank purpose is
  refused and nothing is saved. A wrongly picked kind or a
  mistyped company is corrected on the same form too, old -> new
  with the reason named on the entry and in the CSV; a kind that
  is not visitor or contractor and a blank company are refused
  by name and nothing is saved.
  The overdue-on-site list is computed at an as-of moment the
  manager enters — live entries not signed out whose expected
  departure has passed, with minutes overdue and the host to
  call — never from a hidden clock. On the Today morning list,
  a live entry never signed out stays named with its host once
  its expected departure date has passed or it entered before
  today (still inside overnight), until sign-out is recorded.
  Withdrawing or restoring an entry appends the event, with its
  reason, actor and date, to the entry history, so a restored
  entry still names why it was withdrawn on its screen and in the
  CSV correction note. Restoring an entry dated outside its
  site's life is refused naming the site and its opening or
  closure date, and the entry stays withdrawn; a recorded
  sign-out dated after the site closed blocks restoring the
  same way. Signing out with
  a departure dated after the site closed is likewise refused
  naming the site and its closure date, and the entry stays on
  site until the actual departure day is entered, and closing a
  site before a standing recorded sign-out is refused naming it,
  so the site stays open until the departure day.
  Entries export as CSV
  (`/visitors.csv`) with status on site / departed / withdrawn.
  The **Host board** (`/host-board?asof=YYYY-MM-DD`) reads the
  same log per host as recorded at the end of the date you
  enter: live entries split by kind, departed by then and
  still on site, the departed share (undefined for a host
  with no live entry), sites covered, and the oldest entry
  still on site named with its age; withdrawn entries count
  apart, entries after the date enter no live count, and no
  visit length is assumed. Board CSV (`/host-board.csv`)
  writes one row per host with the as-of date in every row.
  A host respelled in case or spacing is the same host, shown
  under the first recorded spelling, and counts once.
  The **Departure recorder board**
  (`/departure-recorder-board?asof=YYYY-MM-DD`) reads the same
  log per departure recorder as recorded at the end of the
  date you enter: live departures split on/before and after
  the expected departure entered for that visit, the on-time
  share (undefined for a recorder with no live departure),
  sites, hosts, and people covered, and the latest live
  departure named; withdrawn entries count apart, departures
  after the date enter no live count, and no recorder quota
  or on-time target is assumed. A recorder, host, or person
  respelled with different case or spacing is the same one,
  counted once under the first recorded spelling. Board CSV
  (`/departure-recorder-board.csv`) writes one row per
  recorder with the as-of date in every row.
  The **Induction confirmer board**
  (`/induction-confirmer-board?asof=YYYY-MM-DD`) reads the same
  log per induction confirmer (a confirmer, site, host, or person
  respelled with different case or spacing is the same one,
  never two rows) at the end of the
  date you enter: live entries split departed by then and
  still on site, the departed share (undefined for a confirmer
  with no live entry), sites, hosts, and people covered, and
  the latest live entry named; withdrawn entries count apart,
  entries after the date enter no live count, and no confirmer
  quota or departed-share target is assumed. Board CSV
  (`/induction-confirmer-board.csv`) writes one row per
  confirmer with the as-of date in every row.
