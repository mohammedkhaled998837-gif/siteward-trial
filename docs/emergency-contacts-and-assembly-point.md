# Siteward — Emergency contacts & assembly point

## Emergency contacts & assembly point

This page explains the emergency contact card and assembly point
kept for each site.

- **Emergency contacts** (`/emergency-card`): one live card per
  site — the assembly point, the preferred means of reporting an
  emergency, who verified the numbers and when, and the review
  interval in days the manager enters — with named contacts under
  it (name, role or title, phone, duty note). 29 CFR
  1926.35(b)(5) requires the emergency action plan to state the
  preferred means of reporting fires and other emergencies and
  (b)(6) the names or regular job titles of persons or
  departments who can be contacted, (b)(3) requires procedures
  to account for all employees after evacuation, and (f)
  requires telephone numbers of physicians, hospitals or
  ambulances to be conspicuously posted where 911 is not
  available
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35>);
  that text names no assembly point, no review interval and no
  phone format, so the point and interval are entered per site
  and a phone is stored as entered, nothing assumed or
  preselected. Next review due is the verified date plus the
  entered interval; a live card past it is flagged with the days
  overdue, and sites with no live card are counted on the list.
  A second live card for the same site, the same card or contact
  ID twice, and the same person in the same role twice on one
  card are refused by name. Correcting the card (including
  re-verifying the numbers) or a contact, and withdrawing or
  restoring either, needs a reason from the screen, old -> new
  kept on the record; a withdrawn card refuses new contacts and
  contact changes until restored. Cards export as CSV
  (`/emergency-card.csv`), one row per contact carrying site,
  assembly point, reporting means, next review due and status.
  The **Emergency board** (`/emergency-board?asof=YYYY-MM-DD`)
  reads the same register per site at the date you enter: the
  live card verified by then, overdue / due today / in date by
  its entered interval, the not-overdue share (undefined for a
  site with no live card), live and withdrawn contacts and the
  earliest due card; withdrawn cards count apart and cards
  verified after the date enter no count, and no interval is
  assumed. Board CSV (`/emergency-board.csv`) writes one row
  per site with the as-of date in every row. The **Contact
  board** (`/contact-board?asof=YYYY-MM-DD`) reads the same
  register per role or title as recorded at the date you enter:
  live contacts on live cards verified by then, the live share
  (undefined where there are none), sites covered, and the
  latest live contact; withdrawn contacts, contacts on
  withdrawn cards, and contacts on cards verified after the
  date are counted apart, a role with no live contact by then
  is named, no role list or coverage quota is assumed, and
  board CSV (`/contact-board.csv?asof=YYYY-MM-DD`) writes one
  row per role with the as-of date in every row.
