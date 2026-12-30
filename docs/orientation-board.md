# Siteward — Orientation board

## Orientation board

This page explains the board that shows subcontractor
orientation records and who still has to acknowledge them.

- **Orientation board** (`/orientation-board`): the same
  subcontractor orientation records read as a board at a date
  you enter — pending acknowledgement first with days waiting
  since the session, then acknowledged, sessions not yet held,
  and withdrawn, with a per-site-and-company summary (live
  attendees, pending, acknowledged) and the acknowledged share
  of live held attendees, undefined when there are none. A
  held session with an empty roster is named, and an
  acknowledgement dated after the as-of date counts as pending
  at that date. Enter a waiting-over window in days and the
  board names the pending attendees waiting longer than it; no
  acknowledgement deadline is assumed or preselected. No
  federal rule sets an orientation roster or acknowledgement
  form; [29 CFR 1926.21(b)(2)](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21)
  is the instruction duty the orientation records are built
  on, as on the Subcontractor orientation screen. Without an
  as-of date the board lists who is still pending
  acknowledgement. The board exports as CSV
  (`/orientation-board.csv`) with the as-of date and window
  named in every row; its days waiting counts pending
  attendees only, 0 for every other state, so an acknowledged
  or withdrawn attendee never exports as waiting.
