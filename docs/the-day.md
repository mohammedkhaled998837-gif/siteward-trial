# Siteward — The day

## The day

This page walks through one working day in Siteward, screen by
screen, in the order the safety manager meets them.

1. **Today** — overdue work comes first, then work due today, then
   the remaining items. Open the count below the last item to see all
   clear checks. An empty day says “Nothing is waiting today.”
   The checks include overdue corrective actions (oldest first), actions
   due today and later this week, undecided cases, recordable cases learned of
   more than 7 calendar days after the incident (entry is due within 7
   calendar days of receiving the information, 1904.29(b)(3),
   <https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.29>),
   and inspections planned today — a planned inspection missed
   on its day stays named there, with its planned date and days
   past, until it is finished or withdrawn. A privacy-concern case is
   "Privacy Case" on this screen too — in the undecided and
   learned-late lists and in a linked action's source line —
   never the employee's name. Today takes no address parameter:
   a name typed in its address (such as `site=2` hoping to
   filter) is refused naming the parameter, with no Today lists
   shown, instead of being ignored while every site's lists are
   shown as if they were the filtered ones asked for.
2. **Settings → Import** — roster CSV, then hours CSV (formats below). A
   whitespace control character (VT, FF, NEL) at the start or end
   of any import cell — roster, hours, training or permits — is
   refused by line, naming the column and the character code,
   with nothing imported from that row, instead of being trimmed
   away in silence; a poisoned header imports nothing. Import
   takes no address parameter: a name typed in its address
   (such as `site=2` hoping to scope the import) is refused
   naming the parameter, with no import forms shown, instead
   of being ignored while the plain import page is shown as
   if the typed scope applied.
3. **Inspections** — start or plan a round per site (a control
   character such as NUL, BEL or ESC in the inspector, area / trade
   or notes is refused by name with its character code, saving
   nothing — it is not text; tab, and newlines in notes, record as
   before; correcting the round refuses the same characters the
   same way; a whitespace control character such as VT, FF or NEL
   at either end of those fields is refused the same way, never
   silently trimmed into clean text; the round's status choice is
   likewise read as typed, so a value the form never offered is
   refused naming Status and the typed value, on creating and on
   correcting alike, with nothing saved; a parameter name in
   the Inspections address that the page does not read is
   refused naming the parameter, with no rounds shown, instead
   of every site's rounds being shown as if they were the
   filtered list asked for; sending the same live round again —
   same site, date, inspector, area, status and notes — is
   refused naming the standing round, so one round is never
   counted twice, while a withdrawn round does not block
   recording it again); add observations (a control character such as NUL, BEL
   or ESC in the description, observer, where or severity — on
   adding or correcting alike, and in a closure note or withdraw
   reason — is refused by name with its character code, saving
   nothing; a whitespace control character such as VT, FF or NEL
   at either end of those fields is refused the same way, never
   silently trimmed into clean text; tab, and newlines in the long
   texts, record as before)
   with phone photos (JPEG/PNG, checked by content, original kept;
   a file that is only an image signature, a truncated upload, or
   carries bytes after the image end is refused by filename and
   neither the observation nor the photo is saved; a photo opens
   inline, only download=1 downloads it, any other typed
   download value is refused by name showing no photo, and a
   control character in the typed flag is refused naming the
   field and its character code);
   close an observation on the spot with a note (a blank note, an
   already-closed observation, or a withdrawn one is refused by name
   and saves nothing — the recorded closure note is never
   overwritten, and reopening a withdrawn observation is refused
   the same way until it is restored, so its closure stands;
   a closure note over 10000 characters is likewise
   refused by name with its length and the limit, and a note at the
   limit is recorded whole), or spawn a corrective
   action from it; finishing the round lists what is still open, and
   finishing a round that is already done is refused by name, so the
   recorded finish is never recorded twice.
   An observation still open from an earlier day stays named on
   Today, with its site, location, observed date and days open,
   until it is closed with a note or withdrawn. Only the live
   version counts there: a superseded or withdrawn round's copy
   is preserved history, never named beside the current version's
   copy as a second open observation.
   Inspection categories and severity labels are your company's own —
   Part 1904 imposes none. A finished round can be submitted for
   review; the manager can return it with a written reason (blank
   refused), the author reworks it, and resubmission becomes a new
   version beside the returned one with the added/changed/withdrawn
   observations listed. A round awaiting review, and a returned
   round awaiting rework, stay named on Today with their age until
   the reviewer returns it or the author resubmits it; no review
   or rework deadline is assumed. A submitted, superseded, or withdrawn
   version is preserved read-only: its observations cannot be added
   to, edited, closed, or withdrawn, and its photos cannot be
   deleted — corrections happen in the current version. Actions
   spawned from the first version are kept, amended, or withdrawn
   by one recorded decision — never duplicated by the rework, and
   changing that decision needs a written correction reason with
   the old and new choices kept in the action history. The
   decision board (/decision-board) reads those recorded
   keep/amend/withdraw decisions per site at a date you enter,
   with the keep share and the latest decision; no keep target
   is assumed. The
   keep/amend/withdraw decision itself is read as typed: a control
   character around it, or a typed value that is not one of those
   choices, is refused by name — naming the action and what was
   typed — and no decision is recorded. Recalling a
   return before rework starts (reason required) and withdrawing
   a rework both refuse by name, saving nothing, a name over 300
   characters or a reason over 10000, as do submitting, returning,
   and resubmitting the round and deciding its spawned actions;
   recalling and withdrawing a rework back to the previous version
   both work, with reasons. On those same review doors a control
   character (NUL, BEL, ESC, DEL, ...) in a name, reason, action
   title or owner is refused by name with its character code,
   saving nothing — including a whitespace control character such
   as VT, FF or NEL at either end of the typed value, never
   silently trimmed into clean text; tab, and newlines in the
   reasons, record as
   before.
   This workflow is company process; Part 1904 governs none of it.
4. **Injuries & illnesses** — enter the facts once; the program walks
   the decision (below) and states recordable or not, and why, with the
   deciding section. Not-recordable cases are stored with their reasons.
   A control character (NUL, BEL, ESC, DEL and their kin, including a
   trailing VT, FF or NEL) in a case field is refused by name, naming
   the field and the character code, and nothing is saved; tab, and
   newline in the long-text fields, record as before. A parameter
   name the injuries list does not read, such as a mistyped yaer or
   a site typed hoping to filter, is refused naming the parameter
   and no cases are shown, never every site's cases in silence.
5. **Actions** — owner (a named person) and due date required; closing
   requires evidence (photo/document and/or a closing note) and who
   verified it; a rejected fix reopens the action with the reason, and
   the full history is kept. A misspelled verifier name on a closed
   action is corrected from the action screen with a written reason,
   the closure date and evidence standing and the old name and reason
   kept in the history; blank, same name and no reason are refused by
   name and nothing is saved. A reopen reason over 10000 characters is
   refused by name, naming its length and the limit, and nothing is
   saved; a reason exactly at the limit records whole. A control
   character (NUL, BEL, ESC, DEL, …) in the title, owner, detail,
   separate-work reason, closing note, verified-by, reopen reason or
   withdraw reason is likewise refused by name, naming the field and
   the character code, and nothing is saved; tab is whitespace and
   allowed, and newline stays allowed in the long-text fields. The
   check reads each value as typed, so a whitespace control
   character (VT, FF, NEL) at the start or end is refused the same
   way instead of being silently trimmed away. The actions list
   view is open, overdue or all; a typed view that is none of those
   is refused naming the typed value, and no actions are shown,
   never the open list in silence. A present blank view is refused
   naming the blank view, and a control character in the typed view
   is refused naming the field and its code; only absence opens the
   open list. A parameter name the actions list does not read, such
   as a mistyped veiw, is refused naming the parameter and no
   actions are shown, never the open list in silence. A parameter
   name the action detail page does not read is likewise refused
   naming the parameter and no action is shown. Opening a new action from an
   observation or case link reads the typed record number as
   typed: a number that is not an existing record is refused
   naming the typed value and no form is shown, never a blank
   unlinked form in silence; Arabic-Indic digits read canonically.
   An action linked to an observation or injury case belongs at
   that record's site; saving it at another site, or editing it
   onto another site, is refused by name, naming both sites, and
   nothing is saved. A converted action belongs at its source's
   site the same way: editing a drill, hazard report, committee
   decision or exposure sample action onto another site is refused
   naming the source and both sites.
   On the action and inspection detail pages every submission
   names its form (close or reopen; observation or finish); an
   unknown or missing form value is refused naming the typed
   value, and nothing is saved, never a silent page that looks
   like a submission.
   Closure evidence cannot be deleted while
   the action is closed (or withdrawn after closing, since restoring
   returns it to closed) — reopening with a reason is the recorded way
   to correct a wrong attachment, and the delete then works while the
   action is open. After the owner report, a closed action
   has an **effectiveness** check: the manager writes the match text
   that marks a recurrence and chooses the follow-up window in days
   (neither is preselected or defaulted — this is company process,
   not a Part 1904 rule), and the page counts matching observations
   and injury cases at that site after the closure date inside the
   window, with their dates; only the live version of an
   observation counts there, never its preserved copy in a
   superseded or withdrawn inspection round, so one recurrence
   is never counted once per version; a recurrence flags the
   action "closed but recurred" and reopening names it in the reason while the
   closure evidence and history stay on the record. The window is
   read as typed: a spelling like "6_0" or "+60", or a whitespace
   control character (VT, FF, NEL) at either end, is refused by
   name and nothing is checked; Arabic-Indic digits read
   canonically, and tab or ordinary spaces record as before. The
   match text is read as typed too: a control character in it is
   refused naming Match text and its character code, with nothing
   checked, never trimmed away to match the clean words.
6. **Month-end** — pick a site (or all) and a period: hours, case
   counts, TRIR and DART with the arithmetic on the page, printable and
   as CSV (real CSV quoting, and a site name that looks like a
   spreadsheet formula is neutralised with a leading apostrophe).
   A blank period start, period end or site typed in the report
   address is refused naming the blank field, with no figures and
   no CSV — only leaving it out of the address means the current
   month or all sites; a control character in a typed date or site
   is refused naming the field and its character code. Space/tab
   padding around a typed period date reads as the clean date.
   A parameter name in the report address that the page does not
   read is refused naming the parameter, with no figures and no
   CSV, never ignored while the current month is shown.
   A site-hours total above what a site could work in the period
   (24 hours a day for 1,000,000 workers) is refused by name on
   import and on edit, never stored. A whitespace control character
   (VT, FF, NEL) at either end of the corrected hours number is
   likewise refused by name with its character code, never trimmed
   away in silence; tab and ordinary spaces record as before. A
   parameter name in the Hours entries address that the page does
   not read is refused naming the parameter, with no hours rows
   shown, never ignored while every row is shown. One worker's hours across all
   sites are likewise refused by name when they total more than
   24 hours a day in any window — split work between sites is real,
   but 600 hours at each of two sites in a 672-hour period would
   inflate the rate denominator and understate every rate. If no hours are imported for
   the period, the report says so instead of printing a rate over a
   guessed denominator. **Issue**
   the monthly report to freeze it as issued, under the safety
   manager's name: the frozen payload includes each site's TRIR
   count and numerator label as issued, and its SHA-256 hash is
   stored and shown on the issued page, so later corrections or
   settings changes never rewrite an issued report. Monthly issue
   covers exactly one calendar month. Re-issuing — including after
   a withdrawal — creates the next version beside the old one with
   a written reason and a supersedes link; withdrawing marks it
   withdrawn with the figures and the original reason preserved,
   and withdrawing twice or a report that does not exist is
   refused without touching the record. If the latest version of a
   month or quarter was withdrawn, the superseded earlier version
   does not come back: the quarter/annual screen names the
   withdrawn version and issue is refused until a new version is
   issued for that period. A period that has not begun cannot be
   issued, and reissue/withdraw reasons over 10,000 characters are
   refused naming their length. A control character (NUL, BEL,
   ESC, DEL and the like) in a reissue or withdraw reason is
   likewise refused naming the field and the character, with
   nothing frozen or saved; tab and line breaks in the reason
   record whole. The management summary
   counts each round's current version once, with that version's
   live observations — superseded versions and withdrawn
   observations are not counted again. **Owner monthly** (from
   Month-end) assembles the same month for the owner: draft marked
   DRAFT, hours/cases/TRIR/DART per site and combined, inspections
   with completion % and its denominator printed (done/planned
   rounds in the period, e.g. 83.33% (5/6); planned-occurrence
   completion from the inspection plan with denominator planned
   minus cancelled-with-reason — denominator 0 says "not computed", never a guessed %;
   the same breakdown is printed per site and per owner as
   recorded on the plan item, with every missed, late and
   cancelled-with-reason occurrence named by site, area, due date
   and owner, in the draft, the CSV and the issued version — a
   version issued before the breakdown existed keeps its original
   face),
   corrective-action stock-flow and overdue list, warnings frozen
   onto the issued face, and the manager's own narrative. Issuing
   asks the issuer, data cutoff, narrative choice, and names choice
   — nothing preselected — and freezes a version with SHA-256;
   a correction is the next version beside it with a figure diff,
   and withdrawing needs a reason. Issuer over 300 characters, or
   narrative, correction reason or withdraw reason over 10000, is
   refused naming the actual length and the limit, and nothing is
   frozen or saved. A control character (NUL, escape, DEL and the
   like) in the issuer, narrative, correction reason or withdraw
   reason is likewise refused naming the field and the character
   code, and nothing is frozen or saved — including a whitespace
   control character such as VT, FF or NEL at the start or end of
   the typed value, which is checked as written and never silently
   trimmed into clean text. The narrative and names choices are
   likewise read as typed: a control character around the choice,
   or a typed value that is not one of the offered choices, is
   refused naming the field and the typed value, and nothing is
   issued. A site that does not exist is
   refused by name on the draft, the draft CSV and issue — never
   shown or frozen as an all-sites report with zero figures.
   A typed month that is not a calendar month in YYYY-MM form —
   including spellings a bare number parser would silently accept,
   such as an underscored or signed year — is refused by name
   naming the typed value on the draft, the draft CSV and issue,
   and nothing is shown, produced or frozen for it; Arabic-Indic
   digits read canonically. A blank month typed in the draft or
   draft-CSV address is likewise refused naming the blank month —
   never silently replaced by the current month — and a control
   character around the month is refused naming its code; leaving
   the month out of the address still opens the current month. A
   parameter name in the draft or draft-CSV address that the page
   does not read — a typo such as `mont=` — is likewise refused
   naming the parameter (a control character in the name naming
   its code, a blank name named blank), with no figures shown or
   produced; the only parameters are month and site.
   Issuing a month that has not begun, or with a data cutoff date
   after today, is refused by name and freezes nothing — the draft
   stays a preview, as with the other issued reports. It is
   not the OSHA 300A
   (1904.32, <https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.32>)
   and carries case numbers only, never a privacy-case name
   (1904.29(b)(6)–(9)). Training and permit sections count the
   records in the period, or say "not recorded" when there are
   none. The subcontractor-companies section shows hours, cases,
   TRIR and DART by company (own and each subcontractor, all
   subcontractors together, and a named "no company assigned"
   bucket) frozen into the issued payload and its CSV/diff; it
   says "not recorded" only when no company has been created yet.
   No figure is invented. Editing a company with the values it
   already stands with is refused by name and writes no history.
7. **Quarter** — the quarterly report shows per-site and combined
   hours, G/H/I/J/K/L and M1–M6 totals, and TRIR/DART computed from
   quarter cases and quarter hours (never averaged from monthly
   rates), with the numerator labelled. It reconciles line by line
   against the three issued monthlies, combined and per site:
   every difference is named with its cause (for example a case
   reclassified after its month was issued), and an unexplained
   difference is stated as unexplained, never absorbed silently.
   Each site shows its own causes. The combined lines name each site,
   including both sides of a transfer even if the net change is zero.
   An hours correction shows the worker ID or site total, entry dates,
   and hours allocated before and after the correction. A deleted entry
   from an older report may lack identifying details. The same rules
   apply to the annual reconciliation. Issuing either report preserves
   these explanations with its figures for later viewing and printing.
   A quarter cannot be issued while any of its three monthlies is
   missing — the refusal names the missing months. A typed year or
   quarter that is not one is refused naming the typed value (both
   when both are wrong), never blamed on the other field, and
   nothing is issued. A blank year or quarter typed in the address
   is refused naming the blank field, never silently replaced by
   the current year or quarter; only leaving it out of the address
   opens the current quarter. A parameter name in the quarter
   address that the page does not read is refused naming the
   parameter, with no quarter figures shown, never ignored in
   silence while another quarter is shown. When the TRIR
   numerator is unchosen and there is a death, both labelled rates
   (H + I + J and G + H + I + J) are shown, never a bare
   "not chosen". **Reports → Annual report** is the same shape one
   level up: per-site and combined year figures, a Q1–Q4 breakdown
   whose hours and cases sum to the annual line, TRIR/DART from
   annual cases and annual hours (never averaged from quarterly
   rates), and a line-by-line reconciliation against the four
   issued quarters with every difference named by cause. Issuing
   the annual report freezes the figures, quarterly breakdown and
   reconciliation under the safety manager's name with its SHA-256; a year cannot
   be issued while any quarter is missing, and a correction after
   issue is a new version beside the frozen one, only with a
   written reason. A typed annual year that is not one is refused
   naming the typed value, and nothing is shown or issued. A blank
   year in the annual address is refused naming the blank year,
   never silently replaced by the current year, and a control
   character around the year is refused naming its code; opening
   the annual report with no year still shows the current year.
   A parameter name in the annual address that the page does not
   read is refused naming the parameter, with no annual figures
   shown, instead of being ignored while the current year shows.
   The **Issued-reports board** (`/issued-board?asof=YYYY-MM-DD`)
   reads the issued reports per kind (monthly, quarterly, annual,
   owner) at the date you enter: issued by then, standing,
   superseded by a newer version, and withdrawn as now recorded
   (no withdrawal date is stored), the standing share (undefined
   for a kind with none issued by then), and the latest standing
   period, version, and issuer; reports issued after the date
   enter no count, and no period or deadline is assumed. Board CSV
   (`/issued-board.csv`) writes one row per kind with the as-of
   date in every row. The **Issuer board**
   (`/issuer-board?asof=YYYY-MM-DD`) reads the same issued
   reports per issuer exactly as recorded on each frozen
   version at the date you enter: issued by then, standing,
   superseded, and withdrawn as now recorded, the standing
   share (undefined for an issuer with none issued by then),
   the kinds touched, and the latest standing kind, period,
   version, and date; reports issued after the date enter no
   count, and no issuer quota or deadline is assumed. Board
   CSV (`/issuer-board.csv`) writes one row per issuer with
   the as-of date in every row. One issuer respelled with
   different case or spacing on a later frozen version is the
   same row, never two splitting its reports; the first
   recorded spelling stays the row name.
8. **Year-end forms** — per establishment: printable 300 Log, 300A
   Summary with certification and posting reminder, a printable 301 per
   case, and the two ITA CSV files. A blank year or site typed in
   the year-end or ITA address is refused naming the blank field
   and nothing is shown or produced, and a control character around
   either is refused naming its U+ code instead of being trimmed
   into the clean value; only leaving the year or site out of the
   address opens the current year or first establishment. A
   parameter name the year-end or privacy-list page does not read
   (a typo such as yaer or sie) is refused naming the parameter —
   a control character in the name naming its code, a blank name
   named blank — with no figures and no privacy names shown,
   never silently the current year or first establishment.

### Near misses and hazard reports

**Near misses & hazards** records what nearly happened and what
somebody spotted before it hurt anyone: your report id (the identity —
the same id is never recorded twice), the kind you choose (near miss
or hazard, nothing preselected), site, reported date, reporter (named,
or left blank when the reporter is not named), location, what happened
or was seen, and the immediate action taken. This follows the
recommended practice of a simple procedure for workers to report
injuries, incidents including near misses/close calls, and hazards,
with an option to report anonymously (OSHA, *Recommended Practices for
Safety and Health Programs in Construction*, OSHA 3886:
http://www.osha.gov/sites/default/files/publications/OSHA3886.pdf).
No deadline, frequency, or severity scale is built in; those are
company choices, and Part 1904 governs none of this — a near miss is
not a recordable case and never enters TRIR or DART; the month-end
report shows its own near-miss rate beside them (see Rates). Beside
the live/open/converted counts the screen shows the median age in
days of the live open reports (today minus each entered reported
date; the middle age, or the mean of the two middle ages for an
even count — NIST/SEMATECH e-Handbook 1.3.5.1), and every row of
the report CSV carries the same register-wide value as
`median_open_age_days`. Withdrawn and converted reports are
outside it, no live open report is `undefined` on screen and a
blank CSV cell (never 0), and the median sets no deadline: how
long a report may stay open remains a company choice.

A report still unconverted from an earlier day — or converted to
a corrective action that was later withdrawn — stays named on the
Today morning list, with its kind, description, location, site,
reported date and days open (and the withdrawn action named), until
a live corrective action carries it or it is withdrawn on its own
page; no deadline is assumed. The register counts it the same way:
while its action stands withdrawn the report is open in the
live/open/converted counts, in its list, detail and CSV status
(the withdrawn action named on its page), and in the median age
of the live open reports; restoring the action makes it converted
again. A report converts to a corrective action from its
own page: you type
what must be done, the owner, and the due date; the action belongs at
the report's site and links back to the report. Converting the same
report again is refused naming the existing action, so the report is
counted once and the work once. Converting into an identical open
action (same title, site, owner and due date) is refused naming that
action unless separate work is ticked with a written reason, as on
the action screen. A due date before the report's
reported date is refused naming both dates; due on the reported
day itself stands. The same rule holds for a corrective action
linked to an observation or injury case, at entry and at
correction: due before that record's date is refused naming it, and
the same holds when correcting an action converted from a hazard
report, a committee decision or an exposure sample: due before the
report, meeting or sample date is refused naming that source and
both dates, while due on the source day itself stands, and
correcting an observation's date past its linked action's due or
closed date is refused naming that action, so the date stands. A report is corrected from its own
page with a written reason; the correction line on the page and the
`correction` column of the report CSV name the old and new values
with that reason. Correcting a converted report's kind or
description carries into the corrective action description copied
at conversion, named in that action's history, so the owner is
chased with the corrected work; an action description deliberately
rewritten since conversion is untouched. The **Action board** (`/action-board?asof=YYYY-MM-DD`)
reads corrective actions per
site at the date you enter: open overdue, due today, and
upcoming, closed on time or late, and the closed share (undefined
for a site with no counted action), each against
the due date entered for that action — 29 CFR 1926.20(b)(2)
requires frequent and regular inspections by competent
persons ([1926.20](https://www.ecfr.gov/current/title-29/section-1926.20))
but sets no due period, so none is assumed; withdrawn actions
are counted apart, actions created after the entered date and
closures after it enter no closed count, and the board CSV (`/action-board.csv?asof=YYYY-MM-DD`)
writes one row per site
with the as-of date in every row and formula-leading cells
escaped. An overdue owner typed respelled (case or spacing)
is the same owner on this board, counted once under the
first recorded spelling. The **Owner board** (`/owner-board?asof=YYYY-MM-DD`)
reads the same actions grouped
by the owner name as recorded across every site at the date you
enter: counted, open overdue / due today / upcoming, closed on
time or late, the closed share (undefined for an owner with no
counted action), distinct sites, and the oldest overdue action
named; no workload quota is assumed, withdrawn actions count
apart, and board CSV (`/owner-board.csv`) writes one row per
owner with the as-of date in every row; an owner typed again
with different capitals or spacing is the same owner and stays
one row under the first recorded spelling. The **Verifier board** (`/verifier-board?asof=YYYY-MM-DD`)
reads the same actions
grouped by the verifier as now recorded at the date you
enter: standing verified closures closed by then split on
time / late against each entered due date, the on-time share (undefined
for a verifier with none closed by then), sites
and owners touched, and the latest verified closure named;
no verification quota or on-time target is assumed,
withdrawn verified closures count apart, closures after the
date enter no count, reopening clears the recorded verifier,
and board CSV (`/verifier-board.csv`) writes one row per
verifier with the as-of date in every row; a verifier, site,
or owner written again with different case or spacing is the
same one, counted once under the first recorded spelling. The **Action history board** (`/action-history-board?asof=YYYY-MM-DD`)
reads the same
corrective-action history per event type at a date you enter:
assigned, closed, reopened, withdrawn and restored events
dated by then, actions touched, the share of counted events (undefined
where none), and the latest event named with its
action and detail; events dated after that date and undated
legacy rows are counted apart, and the board exports as CSV (`/action-history-board.csv`),
one row per event type with
the as-of date in every row. The list counts live reports split by
kind (near miss / hazard) and by open / converted; a withdrawn report (with
a reason, restorable from its page) is counted in neither, and
a converted report cannot be withdrawn away from its action. A
report recorded at the wrong site cannot move away from a live
action, but once that action is withdrawn the report is open again
and its site is correctable on its page, carrying the withdrawn
action with it so restoring the action stands at the report's
site. Reports
import and export as CSV with columns report_id, kind, site,
reported_date, reporter, location, description, immediate_action (export
adds status, the linked action id, the median open age and the
correction history, and the importer accepts that exported header
back: an open report imports live and a withdrawn one imports
withdrawn with its history, while a converted report is refused by
line naming its linked action, which is not in the file, so the
link is never silently lost); you choose the file
encoding, a comma or semicolon delimiter is read and named, every
error is reported with its line, and any error imports nothing.
Report identity ignores case and spacing variants, so re-importing a
corrected file whose id differs only in case is refused by id and
never counts the same report twice. An identical live report
resubmitted under a new id, on the screen or in an import file, is
refused naming the standing report, and restoring a withdrawn
report identical to a live one is refused the same way; restoring
a report dated outside its site's life is refused naming the site
and its opening or closure date, and the report stays withdrawn;
a withdrawn
report does not block recording it again. The **Hazard board** (`/hazard-board?asof=YYYY-MM-DD&age_days=`)
reads the same register
per site at the date you enter: live reports reported by then split
by kind and by open / converted, the converted share (undefined for
a site with no live report), the oldest open report with its age,
the open reports older than the age in days you enter and those
with no immediate action recorded; withdrawn reports count apart
and reports after the date enter no count, and no deadline is
assumed. Board CSV (`/hazard-board.csv`) writes one row per site
with the as-of date and age days in every row. The **Reporter board** (`/reporter-board?asof=YYYY-MM-DD`)
reads the same register
per reporter as recorded at the date you enter: live reports
split by kind, converted and open, the converted share (undefined
for a reporter with no live report), sites covered,
and the oldest open report named with its age; a blank reporter
reads not named and is never merged into a person; a reporter
typed respelled (case or spacing) is the same reporter and
counts once under the first recorded spelling, withdrawn
reports count apart, reports after the date enter no live
count, and no reporting quota is assumed. Board CSV (`/reporter-board.csv`)
writes one row per reporter with the
as-of date in every row.

### Inspection plan

**Inspection plan** records which inspections are owed, by whom, and
how often. The employer's program must provide for frequent and
regular inspections by designated competent persons (1926.20(b)(2),
<https://www.ecfr.gov/current/title-29/section-1926.20>). Cited
floors follow the item type, not the basis label: excavation daily (1926.651(k)(1),
<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.651>),
scaffold before each shift (1926.451(f)(3),
<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.451>),
crane each shift plus monthly documented (1926.1412(d)/(e),
<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1412>).
On the working calendar a crane item's shift dues run Monday to
Friday, but its monthly documented inspection keeps its due date
even when that date is a Saturday or Sunday, so no month's monthly
inspection is silently dropped.
The **Inspection board** (`/inspection-board?asof=YYYY-MM-DD`)
reads the inspection rounds
register per site at the date you enter: live rounds dated by then
split done / planned past its date / due today, the done share (undefined
for a site with no live round), open and closed
observations, and the oldest open observation with its age;
withdrawn rounds and observations count apart, rounds dated after
the date enter no count, and no round deadline is assumed beyond
the date entered for each round. Board CSV (`/inspection-board.csv`)
writes one row per site with the as-of
date in every row. The **Submitter board** (`/submitter-board?asof=YYYY-MM-DD`)
reads the same rounds per
submitter as recorded at the date you enter: live submissions
split awaiting review / returned / superseded, the returned
share (undefined for a submitter with no live submission),
sites and areas touched, the latest live submission, and the
oldest awaiting one; a submitter respelled with different
case or spacing is the same submitter and counts once, under
the first spelling recorded, and no review deadline or
submitter quota is assumed, withdrawn submissions and
submissions after the date count apart, and board CSV (`/submitter-board.csv`) writes one
row per submitter with the as-of date in every row and
formula-leading cells escaped. The **Returner board** (`/returner-board?asof=YYYY-MM-DD`)
reads the same rounds per
returner as recorded at the date you enter: live returns
split still returned / superseded, the still-returned share (undefined
for a returner with no live return), sites, areas
and submitters touched, the latest live return, and the
oldest still returned round; a returner respelled with
different case or spacing is the same returner and counts
once, under the first spelling recorded, and no return or rework deadline or
returner quota is assumed, withdrawn returns and returns
after the date count apart, and board CSV (`/returner-board.csv`)
writes one row per returner with the
as-of date in every row and formula-leading cells escaped.
The **Severity board** (`/severity-board?asof=YYYY-MM-DD`)
reads the same observations
per severity label exactly as recorded at the date you enter:
live, open, and closed counts, the closed share (`undefined`
when a label has none live), sites touched, and the oldest open
observation; a blank label is named not recorded, withdrawn and
later observations count apart, and no severity scale is
assumed. Board CSV (`/severity-board.csv`) writes one row per
label with the as-of date in every row. The **Observer board** (`/observer-board?asof=YYYY-MM-DD`)
reads the same observations
per observer as recorded at the date you enter: live, open, and
closed counts, the closed share (`undefined` when an observer
has none live), sites touched, and the oldest open observation;
a blank observer is named not recorded and never merged into a
person, withdrawn and later observations count apart, and no
observation quota or closure target is assumed. Board CSV (`/observer-board.csv`)
writes one row per observer with the
as-of date in every row. An observer respelled with different
case or spacing is the same observer, counted once under the
first recorded spelling.
The **Location board** (`/location-board?asof=YYYY-MM-DD`)
reads the same observations
per location as recorded at the date you enter: live, open, and
closed counts, the closed share (`undefined` when a location
has none live), sites, observers, and severity labels touched,
the oldest open observation, and the latest live one; a blank
location is named not recorded and never merged into a place,
withdrawn and later observations count apart, and no location
quota is assumed; a location respelled with different case or
spacing is the same location, counted once under the first
recorded spelling. Board CSV (`/location-board.csv`) writes one
row per location with the as-of date in every row.
The **Evidence board** (`/evidence-board?asof=YYYY-MM-DD`)
reads the photo/evidence
files per site at the date you enter: live observations dated
by then with and without a photo and the photo coverage, and
actions closed by then with and without an evidence file and
the evidence share (undefined on an empty base); files carry
no date of their own, so a file counts with its observation or
action as now recorded, withdrawn observations and records
dated after the date enter no coverage count, and no photo
quota is assumed. Board CSV (`/evidence-board.csv`) writes one
row per site with the as-of date in every row.
A looser frequency, or an owner not recorded competent for a cited
type, is refused naming the paragraph. Other frequencies, calendars,
and the crane monthly due-day anchor are the manager's named
decisions; nothing is preselected. The plan month is read
canonically — Arabic-Indic digits view and generate the same month
as YYYY-MM, never a silent planned zero — and a month that is not a
calendar month is refused naming the typed value. A month or as-of
date typed blank in the plan address is refused naming the blank
field instead of silently using today, and a control character in
either is refused naming the field and its character code; only an
absent as-of date means today. A parameter name the plan does not
read (a typo such as `mont=`) is likewise refused naming the
parameter, with no summary shown, never ignored in silence.
Generating a month
twice creates nothing the second time and says so. Generation
creates an occurrence only inside its site's life: due dates
before the site opened or after it closed are not generated,
and the result names the item, the site and its opening or
closure date, so a closed site never owes planned inspections
nobody can do. A plan item
resubmitted with every field the same is refused naming the standing
item, so its occurrences and the planned denominator are not doubled;
an item differing in any field records as its own. Completion % always prints its
denominator (planned − cancelled-with-reason); late is measured
against the original due date even if the display date moved; a late
crane monthly needs the recorded not-used decision (1926.1412(e)(2)).
Cancel/restore/missed/move all need a written reason on screen.
The **Plan board** (`/plan-board?asof=YYYY-MM-DD`) reads plan
occurrences per site at the date you enter: due by then completed
on time or late, open overdue or due today, missed, and cancelled,
open occurrences due later upcoming, and the completion share (completed
over counted minus cancelled, undefined when that
denominator is empty), each against the entered plan items —
1926.20(b)(2) requires frequent and regular inspections by
competent persons ([1926.20](https://www.ecfr.gov/current/title-29/section-1926.20))
but the entered items set what is owed, so no frequency is
assumed; a completion dated after the entered date was open then,
and the board CSV (`/plan-board.csv?asof=YYYY-MM-DD`) writes one
row per site with the as-of date in every row and formula-leading
cells escaped; an overdue owner respelled with different case
or spacing is one owner, named as first recorded. The **Completer board** (`/completer-board?asof=YYYY-MM-DD`)
reads the same occurrences
per completer as recorded at the date you enter: live
completions split on time and late against each entered due
date, the on-time share (undefined for a completer with no
live completion), sites and areas covered, total late days,
and the latest live completion; completions dated after the
date count apart, and no completion quota or on-time target
is assumed. Board CSV (`/completer-board.csv`) writes one row
per completer with the as-of date in every row. A completer
typed respelled (case or spacing) is the same completer and
counts once, under the first recorded spelling.
Plan text is capped like the other forms (area/title/owner and
completed-by 300 characters, basis/reasons/trigger 10000, refused
naming the actual length and the limit); a control character in a
plan item's area, title, owner or basis, or in an occurrence's
completed-by, equipment decision, reason or event trigger, is
refused naming the field and the character code, and nothing is
saved — including a control character in a plan item choice (item
type, frequency, calendar, competence recorded, shift-duty cover),
which is refused naming the field and the character code instead of
an invisible not-one-of value, and including a whitespace control
character such as VT, FF or
NEL at the start or end of a plan item number (shifts per day, plan
version, weekday, interval days), which is never trimmed into a
clean number, and a plan item number typed in a spelling the
form never offered (such as 1_0 or +1) is refused naming the
field and the typed value, never read as another number;
a plan item starting, or
anchored, past the future-date horizon you chose in Settings (if
any), or active for more than 3660
days, is refused naming the field, date and limit as a likely
wrong year, so owed inspections never vanish into a year nobody
chose; a completion or event date
past your chosen future-date horizon, and a display due date more
than that horizon from its original due date, are refused naming
the dates, and
nothing is saved. A completion date before the plan item was active
or before the month the occurrence is due in, or in the future, is
also refused naming the dates — an earlier inspection cannot count
as this period's on-time completion, and a completion is a fact
that has happened. A URL parameter given more than once with
different values (for example two different sites on the report) is
refused naming the parameter instead of silently showing the first
value's figures.
Only an open occurrence can be completed, missed, cancelled or
moved; a completed, missed or cancelled one refuses further
transitions naming its state, and restore with a written reason is
the way back to open.
