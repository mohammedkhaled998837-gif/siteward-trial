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
  plus the entered validity. The same induction ID twice
  (however the ID is respelled; the refusal names the
  recorded spelling), the
  same visitor with a live record at the same site again
  (however the name is respelled; a withdrawn record does not
  block re-recording), an
  escort or acknowledgement left unchosen, an acknowledged
  record without date or method, a not-acknowledged record
  carrying either, an acknowledgement dated before the
  induction, and an induction or its acknowledgement dated
  before its site opened or after it closed (at recording,
  correction or restore) are refused by name. Correcting a record (including
  a late acknowledgement, or the site when the induction was
  recorded against the wrong one), and withdrawing or restoring it,
  needs a reason from the screen, old -> new kept on the record;
  a correction carrying only the recorded values is refused by
  name and writes no history.
  A live induction still awaiting acknowledgement past its
  induction date stays named on Today with the site, date and
  days pending until the acknowledgement is recorded. An
  acknowledged induction expiring today, or past its entered
  validity, stays named on Today with its valid-through date
  and the days expired until a fresh induction or a correction
  stands, the same valid-through the register reads.
  Records export as CSV (`/visitor-inductions.csv`), one row per
  record carrying site, escort, acknowledgement, valid through,
  status and a `correction_note` column naming every correction
  old -> new with its reason, so corrected values do not read
  as first recorded.
