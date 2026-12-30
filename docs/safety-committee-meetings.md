# Siteward — Safety committee meetings

## Safety committee meetings

This page explains how Siteward records safety committee
meetings, who attended, and the decisions taken.

- **Safety committee** (`/committee`): one record per meeting —
  site, date, chair, who was present and who was absent (chosen
  per attendee, never assumed), and the decisions taken, each
  with an owner and a due date. OSHA's worker-participation
  guidance names establishing a safety committee as a way
  workers partner in safety planning
  (<https://www.osha.gov/sites/default/files/SHP_Worker_Participation.pdf>);
  no federal rule sets this committee's cadence, so the manager
  enters it in days for each meeting and nothing is
  preselected. The next meeting due date is the meeting date
  plus that cadence, and a site whose latest live meeting is
  past it is flagged overdue meeting, never auto-scheduled. A
  decision converts into exactly one corrective action, linked
  both ways; converting again is refused naming the action that
  already exists, so the decision and the work are each counted
  once. A decision past its due date whose action is still open
  — or that was never converted — is flagged overdue on the
  meeting and counted on the list; closed work is not overdue.
  The same meeting ID, or the same attendee in one meeting,
  recorded twice is refused by name. Withdraw and restore need
  a reason; a withdrawn meeting leaves the counts and refuses
  new attendees, decisions and conversions until restored.
  Meetings export as CSV (`/committee.csv`, or one meeting at
  `/committee/<id>.csv`), one row per decision carrying
  attendance counts, next due date, overdue flag and the linked
  action.
  The **committee board** (`/committee-board`) reads the same
  register per site at a date the manager enters: the latest
  live meeting, its next due date from the entered cadence,
  overdue, due today, or in date at that date, the attendance
  share of that meeting (undefined when no attendees are
  recorded or the site has no live meeting, and such sites are
  named), and the decisions still open and overdue — open while
  the linked action is not closed or the decision was never
  converted. Withdrawn meetings are counted apart, and meetings
  after the entered date enter no count. No committee cadence
  is assumed, because the worker-participation guidance sets
  none. Board CSV (`/committee-board.csv?asof=YYYY-MM-DD`)
  writes one row per site with the as-of date in every row and
  formula-leading cells escaped. The **committee decisions
  board** (`/committee-decisions-board`) reads the same
  decisions per owner at a date the manager enters: decisions
  of live meetings held by then, converted and never
  converted, closed, open, and overdue, the closed share
  (undefined when an owner has no counted decision), and the
  oldest open decision named; withdrawn-meeting and
  after-date decisions are counted apart, no closure quota
  is assumed, and its CSV writes one row per owner with the
  as-of date in every row and formula-leading cells escaped.
  The **attendee board** (`/attendee-board`) reads the same
  attendance per attendee at a date the manager enters:
  meetings of live committees held by then where each person
  is listed, present and absent as chosen per attendee, the
  attendance share (undefined when none listed), the sites,
  and the latest counted meeting named; withdrawn-meeting and
  after-date attendees are counted apart, no attendance quota
  is assumed, and its CSV writes one row per attendee with
  the as-of date in every row and formula-leading cells
  escaped.
  The **chair board** (`/chair-board`) reads the same
  meetings per chair at a date the manager enters: live
  meetings held by then, sites touched, attendees listed,
  present and absent, the attendance share (undefined when
  none listed), and the decisions of those meetings
  converted and never converted, closed, open, and overdue,
  the closed share (undefined when no counted decision),
  the latest live meeting, and the oldest open decision
  named; withdrawn and after-date meetings are counted
  apart, no chair quota is assumed, and its CSV writes one
  row per chair with the as-of date in every row and
  formula-leading cells escaped.
