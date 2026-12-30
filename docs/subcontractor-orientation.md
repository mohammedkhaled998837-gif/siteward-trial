# Siteward — Subcontractor orientation

## Subcontractor orientation

This page explains how an orientation session for a
subcontractor crew and its named attendees are recorded.

- **Subcontractor orientation** (`/subcontractor-orientation`):
  one session per subcontractor crew — site, company, session
  date, who presented it and the topics covered — with a roster
  of named attendees under it (name, trade or role, and an
  acknowledgement chosen for each person: `acknowledged` with
  the date and how it was given, or `not_acknowledged`). 29 CFR
  1926.21(b)(2) requires the employer to instruct each employee
  in the recognition and avoidance of unsafe conditions and in
  the regulations applicable to the work environment
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21>);
  that text names no orientation roster, no acknowledgement
  form and no refresher interval, so the session and each
  acknowledgement are the manager's own record, nothing
  preselected and no deadline invented for anyone pending.
  The session screen counts live attendees, acknowledged and
  not acknowledged, shows the acknowledged percent (undefined
  on an empty roster, never zero), and names everyone still
  pending. The same session or attendee ID twice, the same
  person twice on one roster, an acknowledgement left
  unchosen, an acknowledged attendee without date or method,
  a not-acknowledged attendee carrying either, and an
  acknowledgement dated before the session are refused by
  name. Correcting the session or an attendee (including a
  late acknowledgement), and withdrawing or restoring either,
  needs a reason from the screen, old -> new kept on the
  record; a withdrawn session refuses new attendees and roster
  changes until restored. Sessions export as CSV
  (`/subcontractor-orientation.csv`), one row per attendee
  carrying site, company, session date, acknowledgement and
  status.
