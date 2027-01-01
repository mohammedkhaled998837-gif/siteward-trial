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
  past it is flagged overdue meeting, never auto-scheduled, and
  stays named on Today until the next meeting is held; a
  meeting due today is named on Today that morning too. A
  decision converts into exactly one corrective action, linked
  both ways; a decision, or the action it converts into, due
  before the meeting that decided it is refused naming both
  dates, since work cannot be overdue before it was decided.
  Converting again is refused naming the action that
  already exists, so the decision and the work are each counted
  once. Converting into an identical open action (same title,
  site, owner and due date) is refused naming that action unless
  separate work is ticked with a written reason, as on the action
  screen. Converting due after the site closed is refused naming
  the site and closure date, as creating the action by hand is;
  due on the closure day itself stands. A decision past its due date whose action is still open
  — or that was never converted — is flagged overdue on the
  meeting and counted on the list; closed work is not overdue.
  A decision due today that was never converted stays named on
  Today with its owner until the work is completed, before it
  turns overdue tomorrow.
  The same meeting ID, or the same attendee in one meeting,
  recorded twice is refused by name, however the name is respelled;
  the same decision, owner and due date in one meeting, however
  respelled, is likewise refused, including by correction. The identical live meeting
  resubmitted under a new ID is refused naming the standing
  meeting, so it is never counted twice; a withdrawn meeting
  does not block re-recording, and restoring it afterwards — or
  correcting another meeting's chair into a copy of a standing
  one — is refused naming the standing meeting. A chair recorded wrong is
  corrected from the meeting screen with a written reason; the
  old name and reason stay named on the meeting, and the due
  date and counts do not move. A decision owner recorded wrong
  is corrected the same way from the meeting screen; the old
  owner and reason stay named, and the decision's due date and
  the overdue count do not move. When the decision was converted
  to a corrective action that still stands with the old owner,
  the correction carries to that action and is named in its
  history, so the work is chased to the real owner; an action
  deliberately assigned to someone else is untouched. A decision text recorded wrong
  is corrected the same way; the old text and reason stay named,
  and the owner, due date and overdue count do not move. When
  the decision was converted to a corrective action whose title
  still stands as the old decision text, or whose description
  still stands as the exact conversion text, the correction
  carries to that action and is named in its history, so the
  work chased is the corrected work; a deliberately retitled or
  redescribed action is untouched. A decision due date recorded
  wrong is corrected the same way; the old date and reason stay
  named, and the owner and text do not move. A corrected due date
  before the meeting that decided it is refused naming both
  dates, as recording it is. When the decision was converted to
  a corrective action that still stands with the old due date,
  the correction carries to that action and is named in its
  history, so the work turns overdue on the real day; an action
  deliberately due another day is untouched. A correction that would carry
  to the linked open action and make it identical to another open
  action (same title, site, owner and due date) is refused naming
  that action, so the same work is never counted twice.
  Withdraw and restore need
  a reason; a meeting whose decision was converted to a live
  corrective action cannot be withdrawn until that action is
  withdrawn on its own screen, so the meeting and the work stay
  linked. A withdrawn meeting leaves the counts and refuses
  new attendees, decisions and conversions until restored, and
  both stay named with reason, actor and date in the meeting
  history and the CSV correction note after restore. A withdraw
  or restore dated after today is refused naming both dates, so
  the meeting does not leave or rejoin the counts before the
  event exists. Restoring a
  meeting dated outside its site's life (for example after the
  site closed) is refused naming the site, and the meeting stays
  withdrawn.
  Meetings export as CSV (`/committee.csv`, or one meeting at
  `/committee/<id>.csv`), one row per decision carrying
  attendance counts, next due date, overdue flag and the linked
  action. Its `correction_note` column names every chair,
  decision-owner, decision-text and decision-due-date correction
  old to new with
  its reason, so corrected values do not read as first
  recorded.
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
  as-of date in every row and formula-leading cells escaped;
  an owner respelled in case or spacing is the same owner, so
  her decisions stay on one row under the first spelling.
  The **attendee board** (`/attendee-board`) reads the same
  attendance per attendee at a date the manager enters:
  meetings of live committees held by then where each person
  is listed, present and absent as chosen per attendee, the
  attendance share (undefined when none listed), the sites,
  and the latest counted meeting named; withdrawn-meeting and
  after-date attendees are counted apart, no attendance quota
  is assumed, and its CSV writes one row per attendee with
  the as-of date in every row and formula-leading cells
  escaped; an attendee respelled in case or spacing is the
  same attendee, so her meetings stay on one row under the
  first spelling.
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
  formula-leading cells escaped. A chair typed respelled
  (case or spacing) is the same chair on this board, shown
  as first recorded.
