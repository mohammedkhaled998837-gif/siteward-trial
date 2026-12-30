# Siteward — Visitor inductions

## Visitor inductions

This page explains how the induction given to each visitor
before entering the site is recorded.

- **Visitor inductions** (`/visitor-inductions`): one induction
  record per visitor — site, visitor, organisation, host, who
  gave the induction, the date, the topics covered, whether the
  visitor is escorted, and an acknowledgement chosen explicitly:
  `acknowledged` with its date and how it was given, or
  `not_acknowledged`. 29 CFR 1926.21(b)(2) requires the employer
  to instruct each employee in the recognition and avoidance of
  unsafe conditions and in the regulations applicable to the work
  environment
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21>);
  no federal rule sets a visitor induction form, an escort rule
  or a validity period, so the topics, the escort choice and the
  validity in days are entered by the manager for each visitor,
  nothing preselected. The list counts live records,
  acknowledged, pending acknowledgement (named, never counted as
  acknowledged) and expired, shows the acknowledged percent
  (undefined when there are no live records, never zero), and
  names an acknowledged induction past its entered validity as
  expired with the days. Valid through is the induction date
  plus the entered validity. The same induction ID twice, the
  same visitor with a live record at the same site again, an
  escort or acknowledgement left unchosen, an acknowledged
  record without date or method, a not-acknowledged record
  carrying either, and an acknowledgement dated before the
  induction are refused by name. Correcting a record (including
  a late acknowledgement), and withdrawing or restoring it,
  needs a reason from the screen, old -> new kept on the record.
  Records export as CSV (`/visitor-inductions.csv`), one row per
  record carrying site, escort, acknowledgement, valid through
  and status.
