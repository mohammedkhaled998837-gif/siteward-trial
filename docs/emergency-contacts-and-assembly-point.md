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
  entered interval; a live card due today is named on Today as
  due today, and a live card past it is flagged with the days
  overdue, named on Today with its assembly point until the card
  is re-verified, and sites with no live card are counted on the
  list; an open site with no live card at all is named on Today
  with its opening date until a card is recorded, and a live
  card at an open site with no live contact (every contact
  withdrawn, or none added yet) is named on Today with its
  assembly point until a live contact stands on it, so a card
  naming nobody to call never reads as covered.
  A second live card for the same site, the same card or contact
  ID twice, and the same person in the same role twice on one
  card are refused by name; a respelled name or role (case or
  spacing) is still the same person in the same role, on add,
  correct and restore alike, and a withdrawn contact does not
  block re-adding. Correcting the card (including
  re-verifying the numbers and its notes — a submitted blank
  clears the notes, an old form without the field keeps them) or
  a contact, and withdrawing or
  restoring either, needs a reason from the screen, old -> new
  kept on the record; resubmitting a correction with the values
  already recorded is refused by name and writes no history
  line; withdrawing and restoring a card or a contact each stay
  named with reason, actor and date in the record history on the
  card screen and in the CSV correction notes, so a restored card
  or contact never reads as if it was never withdrawn; a withdrawn
  card refuses new contacts and contact changes until restored.
  Restoring a card verified outside its site's life (for example
  after the site closed) is refused naming the site and the
  closure date, and the card stays withdrawn. Cards export as CSV
  (`/emergency-card.csv`), one row per contact carrying site,
  assembly point, reporting means, next review due and status,
  with the card and contact correction history (old -> new and
  the reason) on every row, so a corrected assembly point or
  phone never reads in the file as first recorded.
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
  row per role with the as-of date in every row. One role
  respelled with different case or spacing counts once on the
  contact board, under its first recorded spelling.
