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
  twice, or the same person already on site at the same site, is
  refused by name so one person is never counted twice in an
  evacuation headcount. Sign out with the departure time;
  reopening a sign-out, correcting the host or expected
  departure, and withdrawing or restoring a mistaken entry all
  need a reason from the screen, old -> new kept on the record.
  The overdue-on-site list is computed at an as-of moment the
  manager enters — live entries not signed out whose expected
  departure has passed, with minutes overdue and the host to
  call — never from a hidden clock. Entries export as CSV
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
  The **Departure recorder board**
  (`/departure-recorder-board?asof=YYYY-MM-DD`) reads the same
  log per departure recorder as recorded at the end of the
  date you enter: live departures split on/before and after
  the expected departure entered for that visit, the on-time
  share (undefined for a recorder with no live departure),
  sites, hosts, and people covered, and the latest live
  departure named; withdrawn entries count apart, departures
  after the date enter no live count, and no recorder quota
  or on-time target is assumed. Board CSV
  (`/departure-recorder-board.csv`) writes one row per
  recorder with the as-of date in every row.
  The **Induction confirmer board**
  (`/induction-confirmer-board?asof=YYYY-MM-DD`) reads the same
  log per induction confirmer as recorded at the end of the
  date you enter: live entries split departed by then and
  still on site, the departed share (undefined for a confirmer
  with no live entry), sites, hosts, and people covered, and
  the latest live entry named; withdrawn entries count apart,
  entries after the date enter no live count, and no confirmer
  quota or departed-share target is assumed. Board CSV
  (`/induction-confirmer-board.csv`) writes one row per
  confirmer with the as-of date in every row.
