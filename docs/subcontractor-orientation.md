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
  pending. The same session or attendee ID twice, the
  identical live session resubmitted under a new ID, or
  reached by correcting or restoring another session into
  it (same site, company, date, presenter, topics and
  notes; a withdrawn session does not block re-recording),
  the same
  person twice on one roster (however the name is respelled,
  at add, correct or restore; a withdrawn attendee does not
  block re-recording), an acknowledgement left
  unchosen, an acknowledged attendee without date or method,
  a not-acknowledged attendee carrying either, and an
  acknowledgement dated before the session are refused by
  name — including restoring a withdrawn attendee whose
  acknowledgement now predates a corrected session date —
  as is a session dated before its site opened or
  after it closed, whether reached by creating, correcting
  or restoring it. An acknowledgement is given at the
  session's site too, so one dated after that site closed
  is refused by name at add, correct and restore (the
  attendee or the session), and closing a site before a
  standing acknowledgement is refused naming it. The
  acknowledgement is given by the subcontractor crew too, so one
  dated after that company's engagement ended is refused by name
  at add, correct and restore (the attendee or the session,
  correcting the session's company included), and ending the
  company before a standing acknowledgement is refused naming
  it. Correcting the session (including its notes) or an
  attendee (including a late acknowledgement), and withdrawing or restoring either,
  needs a reason from the screen, old -> new kept on the
  record; a correction carrying only the recorded values is
  refused by name and writes no history. A withdrawn session
  refuses new attendees and roster
  changes, restoring a withdrawn attendee included, until
  restored. Sessions export as CSV
  (`/subcontractor-orientation.csv`), one row per attendee
  carrying site, company, session date, notes, acknowledgement
  and status, with the session and attendee correction notes
  (old -> new and the reason) on every row. Withdrawing and
  restoring a session or attendee stay named, with reason,
  actor and date, in that history on the detail screen and
  in the CSV, so a restored record never reads as never
  withdrawn. Renaming a company on the Companies screen carries
  every session naming it (a respelling is the same company) to
  the new name, so a pending acknowledgement is chased under the
  registered name and the crew never reads as two subcontractors;
  sessions naming another company stand.
