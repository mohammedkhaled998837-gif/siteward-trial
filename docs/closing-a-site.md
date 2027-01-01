# Siteward — Closing a site

## Closing a site

When a site finishes, close it from its Sites page with the closure
date and reason. The closure form itself asks, for every recordable
or severe case still inside its entry/reporting window, who owns
that duty after closure, and a refused closure returns the same
form with your answers kept — closure is always completable from
the screen. A control character (NUL, BEL, ESC, DEL and their
kin) in the closure or reopen reason, a transferred action's new
owner, its closure evidence or verified-by, or an entry/reporting
owner is refused by name, naming the field and the character
code, and nothing is saved; tab, and newline in the reasons and
evidence, stay allowed. Closure is refused, naming every blocker, while it
has open corrective actions without a named new owner or evidence
closure, undecided cases, or a recordable case inside its
7-calendar-day entry window (1904.29(b)(3),
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.29>)
or a severe-event reporting window (1904.39,
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.39>)
without a named owner for that duty — open items are faced, never
silently dropped. Reopening a closed observation after its site
closed is refused naming the site and closure date, so no finding
stands open at a closed site. Closure is also refused, naming the entry and
the entrants, while a confined-space entry at the site shows
people still inside with no exit recorded; record the exit on the
confined-space entries screen first. Closure is likewise refused,
naming the entry and the visitor, while a visitor who signed in
on or before the closure date is still on site with no sign-out
recorded; record the sign-out on the visitors screen first, as a
sign-out dated after closure is refused. Closure is likewise
refused, naming the shift and the worker, while a lone worker at
the site has no safe return recorded; record the return on the
lone-workers screen first, and closing before a recorded lone
check-in or safe return is refused naming that stranded record.
Closing before a standing
equipment assignment or return at the site is likewise refused
naming the latest stranded record, as assigning equipment dated
after closure already is; closing before a standing weather
stop's resume is refused the same way, as resuming work after
closure already is, and closing before a standing fire watch's
sign-off is refused naming the sign-off, as signing off after
closure already is, and closing before a standing fire watch
check is refused naming the stranded check, as recording a
check dated after closure already is, and closing before a
standing lift completion is refused naming it, as completing
a lift dated after closure already is, and closing before a
standing lift approval is refused naming it, as approving a
lift dated after closure already is. Closing before a
standing lift checklist decision (done or not applicable) is
refused naming that check, as deciding an item dated after
closure already is, and reopening a decided checklist item
dated after closure is refused naming the site and closure
date, so no item stands pending at a closed site, and closing
before a standing safety-walk
finding closure is refused naming it, as closing a finding
dated after closure already is, and closing before a standing
job hazard analysis review or sign-off is refused naming that
moment, as reviewing or signing dated after closure already is,
and revising a signed job hazard analysis dated after closure is
refused naming the site and closure date, as reviewing the new
revision dated after closure already is,
and closing before a standing visitor induction acknowledgement
is refused naming it, as acknowledging dated after closure
already is, and closing before a standing orientation
acknowledgement is refused naming it, as acknowledging dated
after closure already is, and correcting the opening past a standing confined
reading's tested day is refused naming that reading, as recording
a reading tested before opening already is, and closing before a
standing lockout transfer is refused naming that transfer, as
transferring a lock dated after closure already is, and closing
before a standing corrective action closure is refused naming it,
as closing an action dated after closure already is; a withdrawn
action due or closed after closure likewise stays withdrawn on
restore, and reopening a closed action after its site closed is
refused naming the site and its closure date, so no action stands
open at a closed site on no day it could be closed again;
reopening on the closure day itself stands, and reopening a
closed safety-walk finding dated after its site closed is refused
naming the site and its closure date the same way.
A privacy-concern case is "Privacy Case" in
the closure form and its refusal errors too, never the employee's
name. After closure the site refuses new hours,
inspections (including a withdrawn inspection restored with a
date after closure, which stays withdrawn), cases, and plan
occurrence completions dated after
the closure date (a completion dated before the site opened is
refused the same way, and closing before a standing completion
is refused naming it; an event-triggered plan occurrence due
outside the site's life is likewise refused naming the site, as
monthly generation never makes one there; closing before a
standing open occurrence is due is refused naming that due date,
and a cancelled occurrence due after closure stays cancelled on
restore, while a cancelled one due inside the site's life still
restores), a worker or
corrective action moved onto it by edit, and a permit issued or
imported starting after the closure date, or a standing permit
ending after it (one that started before and is already closed or
cancelled can still be recorded; closing a site before a standing
permit's end is likewise refused naming the permit end);
correcting a worker or action that already
sits there without moving it still works. Renaming a site carries
the permits and shared-log references that name it as text to the
new name, and the site page names each correction old -> new with
its date; an issued month keeps the name it was issued under. Its records
stay in period and year totals and its 300 Log stays printable:
closure ends operations, not record duties, and records are retained
5 years following the year they cover with the stored log updated
during that period (1904.33,
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.33>).
Reopening with a reason is possible; a site with records can be
closed but never deleted. A closure date past the future-date
horizon you chose in Settings (if any) is refused naming the
date — recording a closure closes the site at once — and
closure/reopen reasons over 10000 characters are
refused naming the actual length and the limit. The closure form's
per-action transfer owner and verified-by and per-case
entry/reporting owner over 300 characters, and closure evidence
over 10000, are likewise refused naming the field, actual length
and limit, saving nothing.

### Companies and subcontractors

**Companies** (`/companies`) records your own company and each
subcontractor company (name, kind chosen by you, contact, scope).
A control character (NUL, escape, DEL and the like) in the name,
contact or scope is refused by name with its character code and
nothing is saved — it is not text, and stored whole it would split
the company from the same one typed cleanly; a whitespace control
character (VT, FF, NEL) at the start or end of the name, contact or
scope is refused the same way rather than trimmed away in silence;
tab, and line breaks in the scope, record as before. The kind
choice is read as typed the same way: a control character around
own or subcontractor is refused naming the field and its character
code, and a typed value the form never offered is refused naming
the typed value, with nothing saved on create or edit.
Assign workers through the roster `company` column or a worker's edit
screen; the Workers screen shows each worker's company. The
**Worker board** (`/worker-board?asof=YYYY-MM-DD`) reads the same
roster per site at the date you enter: workers hired on or before
then, with a company or none, employee and subcontractor counts,
the company share (undefined for a site with no dated worker),
and the latest hire; workers hired after the date, workers with
no hire date recorded, and workers assigned to no site are named
apart and enter no dated count, and no headcount rule is assumed (the
annual summary states the average number of employees,
[29 CFR 1904.32](https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.32)).
Board CSV (`/worker-board.csv`) writes one row per site with the
as-of date in every row.
The **Company board** (`/company-board?asof=YYYY-MM-DD`) reads the
same register with the current roster assignment at a date you
enter: each company active or engagement ended by then (1904.31
sets no engagement rule, so only the entered ended date ends
one), its currently assigned workers hired by then, the sites
they cover, and its share of assigned dated workers in Decimal (undefined
when there are none); an ended company still carrying
assigned workers is named, and hired-after, missing-hire-date,
and unassigned workers count apart. Assignment is today's roster
only — no assignment history is invented. Board CSV (`/company-board.csv`)
writes one row per company with the as-of
date in every row. A
parameter name in the Workers address that the page does not
read is refused naming the parameter, rather than ignored
while every worker is shown as if they were the filtered list
asked for. For any
period and site the Companies screen, Month-end ("By company") and
the owner monthly report show hours, recordable and DART cases, TRIR
and DART rate per company, all subcontractor companies together, and
a named "no company assigned" bucket for hours/cases whose worker
has no company (including site-grain hours). A typed period that is
not valid dates, a reversed period, or a typed site that is not an
existing site number is refused by name naming the typed value, and
no company figures are shown — the current month or all sites are
never substituted in silence. A blank typed period start/end or
site in the Companies address is refused the same way naming the
blank field; leaving it out of the address opens the current
month at all sites as before. A parameter name in the Companies
address that the page does not read is refused the same way
naming the parameter, rather than ignored while the current
month is shown as if it were the period asked for. A control character in the typed
period or site is refused the same way naming the field and its
character code, rather than trimmed away into another site's
figures; tab and Arabic-Indic site digits read as before. Company rows plus the
unassigned bucket equal the main total, which counts every hour and
case once — company views are never summed into a second total.
Attribution follows the worker's recorded payroll company; recording
duties for workers supervised day to day are 1904.31 (<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.31>),
and the day-to-day-supervised flag stays on the worker record.
Correcting a worker's company (or a company's name/kind/contact/
scope) from the screen moves that worker's hours and cases between
company rows, leaves the main total unchanged, and is recorded under
Corrections with old → new; issued reports stay frozen as issued, so
a correction reaches the owner only as the next issued version with
its diff. Ending a company's engagement needs a date and a reason,
keeps every record, and can be reopened with a reason; a company is
never deleted, and a duplicate company name is refused — case,
invisible-format, extra-whitespace and NFC/NFD variants are
the same company, on
create, on correction and in the roster `company` column, and the
stored spelling is canonical (NFC, no invisible format
characters, single spaces). An end
date past your chosen future-date horizon is refused naming the
date (recording an end ends the engagement at once). New work dated after the end
is refused by name wherever it names that company's worker — hours
or training imported for them, an injury case, or a permit naming
them under any company — while historical records from before the
end still record; and a company cannot be ended before records it
already has — worker hires, hours, training, standing PPE issues,
equipment assignments, live lone shifts, toolbox attendance,
injury cases or permits (including a permit under another
company naming its workers)
dated after the end — which are named with
their latest date (a withdrawn PPE issue, lone shift or toolbox
talk does not block the end;
restoring it afterwards is refused; a cancelled permit, its own
or one naming its workers under another company, does not block
the end either, as it authorizes nothing and is never reopened,
while a standing or closed permit starting after the end does). End/reopen
reasons over 10000
characters are refused naming the actual length and the limit; a
control character in an end or reopen reason is refused naming the
field and the character code, and nothing is saved (tab and line
breaks record as before), and
assigning a worker who does not exist names that worker. Design:
`docs/training-permits-subcontractors.md` §3/§5.
