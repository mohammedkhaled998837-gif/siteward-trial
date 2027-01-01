# Siteward — Import formats and behaviour

## Import formats and behaviour

This page explains the files Siteward imports, the columns each one
needs, and what happens when a file is wrong.

Roster CSV columns: `employee_id, full_name, job_title, site, hire_date,
employment_type` (`employee` or `subcontractor`), optionally
`date_of_birth, sex, address, day_to_day_supervised, company` (used on
the 301; workers you supervise day to day go on your records, 1904.31,
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.31>).
The month-end report therefore shows two labelled counts: **main**
recordable cases (all workers on site) and the **log view** (payroll
employees plus workers supervised day to day). A recordable case for a
worker recorded as not supervised day to day stays in the main count,
is left out of the log view, and carries an explicit 1904.31 warning
on the report and on the case screen naming the case: the recording
employer is the employer who supervises the worker day to day, and
employers must coordinate so the case is recorded once, on one log (1904.31,
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.31>).
Correcting `day_to_day_supervised` on the worker screen moves the case
into the log view and clears the warning; a case whose supervision is
not recorded is shown as unclassified, never guessed into the log view.
The site must match a site you created. `company`, when the column is
present, must name a company created on the Companies screen — your
own company for employees, a subcontractor company for subcontractor
workers; an unknown, empty, or wrong-kind company cell is an error by
line and imports nothing, never a guessed company. A hire dated after
that company's engagement ended is likewise refused by line, naming
the company and both dates — reopen the engagement first if the
ending was wrong; a hire from before the engagement ended is a
historical record and still imports. A `hire_date` past the
future-date horizon you chose in Settings (if any), or a
`date_of_birth` in the future, is likewise
refused by line naming the field and date — the same guards as the
worker edit screen, so a wrong year cannot be stored by import. The
edit screen's text caps apply on import too — `employee_id`,
`full_name` and `job_title` at most 300 characters, `address` at
most 1000 — refused by line naming the field, its length and the
limit, with nothing imported from that row; a value exactly at the
limit imports whole. A control character (NUL, escape, DEL and the
like) in any of those four fields is likewise refused by line,
naming the field and the character code — it is not text and is
never stored; a tab is ordinary whitespace and imports as before.
Re-importing an updated roster updates workers by `employee_id` and
reports added / updated / unchanged.
Editing a worker on screen enforces the same `employment_type` values (`employee`
or `subcontractor`): any other value, or a blank, is refused
by name and nothing from that edit is saved. A control character (NUL,
escape, DEL and the like) in the employee ID, full name, job title or
address is likewise refused on the edit screen, naming the field and
the character code, with nothing saved; a tab is ordinary whitespace
and a multi-line address records as before. The edit screen's choices (sex,
day-to-day supervision, employment type) are read as typed: a
control character in one is refused naming the field and its code, and
an unknown choice is refused naming what was typed, with nothing saved.

Hours CSV columns (per worker): `employee_id, site, period_start,
period_end, hours_worked`; per site, the same without `employee_id`.
Each site period is supplied in one grain only: a site total that
overlaps per-worker rows for the same site (or per-worker rows over an
existing site total) is refused by line, because the same hours in
both grains would count twice. Switching grain for a new,
non-overlapping period imports normally. A refused hours row is
never recorded, so its period does not block a later valid row that
overlaps only the refused one. A per-worker period
starting before that worker's recorded `hire_date` is refused by
line naming the hire date — hours worked before the worker was
hired would inflate the rate denominator. A period straddling the
hire date is refused whole rather than split by guesswork; a
period starting on or after the hire date imports normally. A
period ending past your chosen future-date horizon is refused by
line naming the date: hours are actual hours worked, so a
wrong-year period would strand the real month with no hours; a
period ending within that horizon imports normally, and with no
horizon chosen none is refused for being far ahead. This is a
typo guard you set, not an
OSHA period rule. A control character (NUL, escape, DEL and the
like) in the `employee_id` or `site` column is likewise refused by
line, naming the field and the character code — it is not text, is
never silently canonicalised into a match, and nothing is imported
from that row; a tab is ordinary whitespace and imports as before.
A hours period crossing a month boundary (for example 25 January to
7 February) is allocated only by the method chosen in Settings —
split by calendar days, counted whole in its start month, or hours
supplied ending at month end (cross-month rows then refused by line).
There is no default: until a method is chosen, reports flag the
cross-month period and leave its share unallocated instead of
counting the whole period in its start month. The chosen method is
written in the report and its CSV.
`hours_worked` is one plain number — digits with an optional decimal
point (Arabic-Indic digits are accepted and stored canonical) — the
same format the hours edit screen reads. Exponent (`1e2`), underscore (`1_0`),
signed (`+40`), `NaN`/`Infinity` and superscript forms are
refused by line on import and by name on edit, never read as a
different-looking number.
Whole numbers elsewhere — a site number in a report or year-end
address, the calendar year on the year-end and ITA screens, the numeric Settings values (training alert horizon,
hot-work fire watch), the hour and minute of an incident time, and
the days-away and restriction day counts on an incident —
are read the same way: Arabic-Indic digits are accepted and stored
in their canonical spelling (an incident time as `HH:MM`), and a
superscript or other non-digit form is refused by name with nothing
saved or produced, never a server error. A control character in a
Settings choice or numeric value — including a whitespace control
character such as VT, FF or NEL at the start or end, which trimming
would otherwise remove silently — is likewise refused by name,
naming the field and the character, with nothing saved.
Hours are actual hours worked — the denominator of every rate and the
total-hours figure on the 300A (exclude vacation, sick leave, holidays;
<https://www.osha.gov/sites/default/files/OSHA-RK-Forms-Package.pdf>).

For every import:

- Choose the **file encoding** explicitly: UTF-8 or Windows-1256 (Excel
  on Windows often saves Arabic names as Windows-1256). Decoding is
  strict; a file that cannot be read in the chosen encoding is rejected
  with a clear message and 0 imported — no character is ever dropped or
  replaced. An encoding value that is not one of the choices offered is
  refused naming the typed value (or its control-character code), with
  0 imported.
- Comma and **semicolon** delimiters are both read; the result screen
  shows which delimiter was detected.
- The whole file is checked first and **every error is reported at
  once, with line numbers**: missing/empty required cells (never filled
  with a program value), unknown site or employee, duplicates,
  overlapping hours periods, dates that do not fit the chosen format,
  negative, non-numeric, or non-finite (`NaN`/`Infinity`) hours, and
  unknown or duplicated columns, named in the error — an extra column
  is never silently ignored, because its values would be lost, and a
  duplicated column imports nothing at all, because keeping either
  value would silently discard the other. A file
  with errors imports nothing —
  the result says **0 imported** — unless you explicitly confirm
  importing only the valid rows, seeing exactly which lines are skipped.
  Each upload waiting for that confirmation is its own pending file:
  uploading in another window never replaces it, and confirming
  re-checks the file against the records as they stand then. The
  **Pending-import board** (`/pending-board?asof=YYYY-MM-DD`) reads
  the waiting uploads per kind (roster, hours) at the date you
  enter: uploads that had arrived by then, still held, and settled
  as now recorded (no settled date is stored), the held share
  (undefined for a kind with none arrived by then), and the oldest
  held file with its upload date and days waiting; uploads after
  the date enter no count, and no confirmation deadline is assumed.
  Board CSV (`/pending-board.csv`) writes one row per kind with the
  as-of date in every row.
- Every applied file is a numbered **batch** identified by its content
  hash. Applying the same file again is rejected and totals do not
  change. The **Import board** (`/import-board?asof=YYYY-MM-DD`)
  reads the same batches per kind at the date you enter: applied
  by then, standing or reversed by then (a reversal dated after
  the entered date still stood then), the standing rows imported,
  the latest standing file, and the standing share (undefined
  when none was applied by then); batches applied after the date
  count apart, no date is assumed, and the board CSV
  (`/import-board.csv`) names the date in every row. A batch can
  be **reversed** from the Import screen, which
  removes/restores exactly its rows; after reversal the file can be
  applied again. Reversing a roster batch is refused by name while
  later hours, live cases, training records or permits name a worker
  it added — reversing those later records first is the way back, so
  no record is orphaned and no rate loses its worker. Reversal also
  re-checks the rows the batch itself wrote: a worker or hours entry
  corrected on screen since the import is named with the field that
  changed and the reversal is refused, so a later correction is never
  silently discarded; a batch applied before applied values were
  recorded is refused the same way for its updated workers and hours
  entries, which are corrected on screen instead.
- Submissions are limited to **20 MB**, a single CSV field to
  131,072 characters, and an uploaded file name to 300 characters;
  a file name containing a control character is likewise refused by
  name, naming the upload field and the character, with nothing
  saved. Over any limit the refusal names the limit
  and says 0 imported — never a bare server error. An oversized or
  malformed declared length is refused by name before the body is
  read, so a huge declared body cannot hold the program waiting.
  A submission that arrives incomplete — fewer bytes than declared,
  or the connection closing mid-body — is refused by name with the
  byte counts and saves nothing; the part that arrived is never
  saved as if it were whole.
  Only the latest valid-rows-only offer per import kind is kept; a
  new attempt
  replaces the previous offer instead of accumulating them.
- The same double-entry guard covers the screen: recording a case
  that matches an existing one on worker, date, and description is
  refused naming the existing case number — the worker match counts
  a name typed by hand against the same person's roster-linked case
  (and the other way round), because the log counts the person, not
  the way the name was entered — and creating an identical
  open action (same title, site, owner, due date) is refused naming
  it — a genuinely separate case or action goes through only with
  the confirmation ticked and a written reason, kept in the audit
  history. The confirmation box counts only when ticked: a typed
  value other than the tick itself is refused by name, naming the
  typed value, on creating and on editing alike, and never counts
  as a confirmation. That reason is limited to 10000 characters, like every
  other reason in the program, on creating and on editing alike;
  over the limit is refused by name and nothing is saved. Editing runs the same guard, excluding the record itself:
  an edit that would turn a case or open action into a copy of
  another is refused the same way, so the 300 Log and rates are not
  double-counted through the correction screen either. Closing an already-closed action is refused and the
  recorded evidence is never overwritten. Action titles are limited
  to 300 characters, named in the refusal; detail belongs in the
  Detail field.

Sample files, including dirty ones with every error by line, are in
[fixtures/](../fixtures/README.md). The Q1 2027 quarter story — a site
opening mid-quarter, a site closing, a manager handover, a returned
round, issued monthlies, and the reconciling quarter — is in
[fixtures/quarter/](../fixtures/quarter/README.md).
