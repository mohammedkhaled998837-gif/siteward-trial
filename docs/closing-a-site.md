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
silently dropped. A privacy-concern case is "Privacy Case" in
the closure form and its refusal errors too, never the employee's
name. After closure the site refuses new hours,
inspections, and cases dated after the closure date, a worker or
corrective action moved onto it by edit, and a permit issued or
imported starting after the closure date (one that started before
can still be recorded); correcting a worker or action that already
sits there without moving it still works. Renaming a site carries
the permits and shared-log references that name it as text to the
new name. Its records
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
already has, which are named with their latest date. End/reopen
reasons over 10000
characters are refused naming the actual length and the limit; a
control character in an end or reopen reason is refused naming the
field and the character code, and nothing is saved (tab and line
breaks record as before), and
assigning a worker who does not exist names that worker. Design:
`docs/training-permits-subcontractors.md` §3/§5.
