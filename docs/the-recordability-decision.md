# Siteward — The recordability decision

## The recordability decision

A case is recorded when it is work-related, is a new case, and meets a
recording criterion (1904.4). The form asks, in order:

1. **New case?** (1904.6 — no earlier recorded case of the same type on
   the same body part, or fully recovered and a new event brought it
   back.)
2. **Work-related?** (1904.5 — an event/exposure in the work
   environment caused, contributed to, or significantly aggravated it;
   the 1904.5(b)(2) exceptions, such as a motor-vehicle accident in the
   company parking lot while commuting, are listed explicitly.)
3. **General criteria** (1904.7): death; days away from work;
   restricted work or job transfer; medical treatment beyond first aid
   (the complete first-aid list, 1904.7(b)(5)(ii), is shown on the form —
   sutures, for example, are medical treatment, butterfly bandages are
   first aid); loss of consciousness; a significant injury or illness
   diagnosed by a physician or other licensed health care professional.
4. **Special criteria** (1904.8–1904.11): needlestick/sharps
   contaminated with another person's blood or other potentially
   infectious material (recorded as a privacy case), medical removal
   under an OSHA standard, occupational hearing loss (standard
   threshold shift and total hearing level tests), tuberculosis after
   exposure to a known active case.

Source for all four steps:
<https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1904/subpart-C>

A tick-box on the case form is read as typed: only the ticked
value counts as ticked, an unticked box is absent, and any other
typed value (such as `death=0` or `privacy_case=no`) is refused
naming the box and the typed value, with nothing saved — it is
never read as ticked and recorded as the opposite of what was
typed. The work-related exception and special-criterion choices
are likewise read as typed: a value the form never offered is
refused naming the choice and the typed value, with nothing
saved, instead of being stored and ignored by the decision.
Each recordable case is classified once, by its most serious outcome — (G)
death, (H) days away, (I) job transfer/restriction, (J) other
recordable — with both day counts entered; counting starts the day
after the injury and may stop at 180 calendar days for the combination (1904.7(b)(3)–(4)).
On the log, summary, and ITA files, column (K)
counts days away only for (H) cases and column (L) counts restricted
days only for (H)/(I) cases, so a death case's stored day counts
never enter the K/L totals and the case lines sum to the printed
totals (<https://www.osha.gov/recordkeeping/forms>).
Privacy-concern cases show "Privacy Case" on the log
instead of the name, and the year-end screen produces the separate
confidential list of case numbers and names (1904.29(b)(7)–(9),
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.29>);
the 301 keeps the employee-name field the form itself asks for and is
flagged as a privacy-concern case, with access limited under 1904.35. If facts change, edit the case
and the decision is re-walked; the log is kept current during the
5-year retention period (1904.33). Case numbers run per
establishment per year, so a case corrected onto another
establishment's log, or into another year's log, takes that log's
next free number (old -> new in the audit trail) instead of
duplicating a number already standing there. A recorded case date past
your chosen future-date horizon — incident, learned, date of
death, or 301 completed — is refused naming every such date, and
nothing is
saved; a case is a fact that has happened, not a plan. A control
character (such as NUL, BEL or ESC) in the employee name, job
title, location, description, body part, object/substance,
employee address, physician, treatment facility, the 301
narratives, the completed-by name, title or phone, or the
separate-case reason is likewise refused naming the field and the
character code, and nothing is saved; tab, and newline in the
long-text fields, are ordinary text. Sex on the case is M, F, or
blank if unknown, as the ITA case file takes it; any other letter
is refused by name and nothing is saved.

**Severe events are reported separately from recording** (1904.39,
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.39>):
a work-related fatality within 8 hours; in-patient hospitalization,
amputation, or loss of an eye within 24 hours. The case screen flags
these with the reporting routes. A fatality is flagged only when the
death occurs within 30 days of the incident; a death after that is
still recorded as a (G) case, with no 8-hour flag, and a case decided
not work-related or withdrawn as entered in error is not flagged. The
reporting window runs from finding out about the severe event, so at
site closure a death weeks after the incident was learned of still
needs a named reporting owner on the day of the death and the day
after (only dates are known, not hours). A death after the 30-day
window does not move that anchor: a separate 24-hour duty still
runs from the date the incident was learned of.
