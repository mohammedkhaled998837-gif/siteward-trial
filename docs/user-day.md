# Siteward — the safety manager's day

Siteward is for the safety manager of a contracting company that runs several
construction sites at once. This document is the day the program must walk
from start to finish: what the manager sees, what files go in, what comes
out, and which official rule governs each step. The verified rule text and
exact citations live in [sources.md](sources.md); this file is the walk.

Out of scope: work permits and payroll. Siteward does not price work, pay
people, or issue permits.

## Before the day starts: settings the user chooses

The program never hides behind a default for a country rule. On first run
the manager is asked, and the answers are stored as named settings:

- **Country / recordkeeping regime** — e.g. "United States — OSHA 29 CFR
  1904". The recordability questions, the 300/300A/301 forms, and the ITA
  submission file in this document are that regime's rules. A different
  country is a different named setting with its own sources, added only
  when its rules are sourced.
- **Establishments (sites)** — OSHA records are kept per establishment
  (1904.30). The manager creates each site once: site name, address,
  NAICS code, and whether it is its own establishment for recordkeeping.
  Every roster row, hour entry, inspection, case, and action belongs to
  exactly one site, so a log or a rate can always be produced per site.
- **Date format for imports** — the manager picks the format their files
  use (ISO `YYYY-MM-DD`, or day-first `DD/MM/YYYY`, or month-first
  `MM/DD/YYYY`). The program never guesses: a value like `05/01/2026` is
  only read under the format the user chose, and a file whose dates do not
  fit the chosen format is rejected with line numbers (see step 2).
- **Company details for the forms** — legal name, address, NAICS, average
  number of employees and total hours are collected when the 300A summary
  and the ITA file need them, not invented.

Sources: 29 CFR 1904 —
<https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1904>;
OSHA recordkeeping hub — <https://www.osha.gov/recordkeeping>.

## Step 1 — Open the program: overdue actions first

The first screen answers "what is late?" before anything else:

- Corrective actions past their due date, oldest first, each with site,
  owner, due date, and the inspection or case it came from.
- Actions due today, followed by those due later this week.
- Cases recorded but not yet entered on the log within the 7-calendar-day
  window (1904.29(b)(3)), and cases whose classification is still
  undecided.
- Inspections planned for today, if the manager schedules them.

Open the count below the last item to see which checks are clear.
With all 71 clear, Today says “Nothing is waiting today.” Setup reminders
remain visible. Choose **Settings → Import** to load files, **Reports →
Hours** to correct an entry or **Inspections and actions → Actions** to
follow up. Each register groups its related boards above the heading.

## Step 2 — Import the worker roster and hours

Two ordinary CSV files, the kind a spreadsheet or HR export produces.
The worked examples use Latin letters. You can also import names in
other alphabets, quoted fields containing commas and dates in the format
chosen in Settings.

**Roster file** (`fixtures/clean/roster.csv` is the worked example):

| column | meaning |
| --- | --- |
| `employee_id` | the company's own ID, unique per worker |
| `full_name` | as it should appear on the 300 log |
| `job_title` | job title (goes on the 300 log for a case) |
| `site` | site name, must match a site the manager created |
| `hire_date` | in the chosen import date format |
| `date_of_birth`, `sex` | needed for the 301 and the ITA case file |
| `employment_type`, `day_to_day_supervised` | e.g. `employee`, `subcontractor` — whose record the case goes on depends on day-to-day supervision (1904.31), so the program asks rather than assumes |

**Hours file** (`fixtures/clean/hours.csv`): one row per worker per period (or
per site per month, if that is all the company tracks — the manager
chooses which grain the company supplies, once, in settings):

| column | meaning |
| --- | --- |
| `employee_id` | must exist in the roster |
| `site` | site the hours were worked at |
| `period_start`, `period_end` | the period the hours cover |
| `hours_worked` | actual hours worked in that period |

Hours are the denominator of every rate (step 6) and the "total hours
worked by all employees" figure on the 300A and in the ITA file, so they
are imported, not typed from memory at month-end.

**Import behaviour (applies to every import in the program):**

- The whole file is checked first and **every** error is reported at once,
  each with its line number: missing field, unknown site, unknown
  employee, duplicate row, date that does not fit the chosen format,
  negative or non-numeric hours.
- A file with errors imports nothing and says so. The program never says
  "success" when zero rows went in, and never imports half a file
  silently: the manager fixes the file (or explicitly confirms importing
  only the valid rows, seeing exactly which lines were skipped).
- Re-importing the same roster updates existing workers by `employee_id`
  instead of duplicating them; the result screen says how many were
  added, updated, and unchanged.

The dirty examples in `fixtures/dirty/` show each of these failures with
the line numbers the program must report.

## Step 3 — Inspection round: observations with photos

The manager walks a site and records the round:

1. Start an inspection: site, date, inspector, area/trade covered.
2. Add observations one by one: what was seen, where, severity as the
   manager judges it, and **photos** (JPEG/PNG from a phone camera;
   `fixtures/clean/inspection-photo.jpg` stands in for one). The original
   file is kept with the observation, not just a thumbnail.
3. Each observation can spawn a corrective action (step 5) on the spot,
   or be closed immediately if fixed on the spot — with a note of what
   was done.
4. Finish the round: the program lists observations still open, so
   nothing found on the walk is left without an owner or a closure.

No official form governs an inspection round; it is the manager's own
record. The program therefore imposes no invented categories: severity
labels and area names are the company's, set by the user. Withdrawing a
round or an observation needs a written reason; withdrawing it again,
restoring one that was never withdrawn, or reopening an observation
that is not closed is refused by name — naming the first withdraw
reason where there is one — and changes nothing, so the correction
history never gains a second, false entry. Resubmitting the
identical live round (same site, date, inspector, area, status
and notes) is refused naming the standing round; a withdrawn
round does not block re-recording it.

## Step 4 — An injury: the recordability decision, with why

When someone is hurt or becomes ill, the manager enters the facts once —
who, site, date/time, where it happened, what the worker was doing, what
happened, the injury/illness and body part, treatment given — and the
program walks the decision questions of 29 CFR 1904 in order, showing
the rule behind each question:

1. **Is it a new case?** (1904.6) — or a recurrence of a case already
   recorded, with no new event or exposure?
2. **Is it work-related?** (1904.5) — did an event or exposure in the
   work environment cause or contribute, or significantly aggravate a
   pre-existing condition? The regulatory exceptions (e.g. symptoms
   merely surfacing at work, voluntary wellness activity, eating/drinking,
   personal tasks outside assigned hours, motor-vehicle accident in the
   company parking lot while commuting) are asked explicitly, not assumed.
3. **Does it meet a general recording criterion?** (1904.7) — any of:
   death; days away from work; restricted work or job transfer; medical
   treatment beyond first aid (the 1904.7(b)(5) first-aid list is shown
   so "beyond first aid" is judged against the list, not from memory);
   loss of consciousness; a significant injury or illness diagnosed by a
   physician or other licensed health care professional.
4. **Does a special criterion apply?** (1904.8–1904.12) — needlestick /
   sharps contaminated with another person's blood or other potentially
   infectious material; medical removal under an OSHA standard;
   occupational hearing loss (STS and total hearing level tests);
   tuberculosis infection after exposure to a known active case
   (1904.8 needlestick/sharps, 1904.9 medical removal, 1904.10 hearing
   loss, 1904.11 tuberculosis).

The outcome screen states the decision **and the reason in plain words**,
citing the section that decided it, e.g.:

- "Recordable — days away from work (1904.7(b)(3)). Enter on the 300 log
  for [site] within 7 calendar days (1904.29(b)(3))."
- "Not recordable — treatment was first aid only as listed in
  1904.7(b)(5)(ii), and no other criterion is met."
- "Not recordable — not work-related: [exception], 1904.5(b)."

A not-recordable case is still stored with its facts and the decision, so
the company can show later why it is not on the log.

Separately from recording, the program flags the severe-event reports
of 1904.39 the moment the facts match: a work-related fatality must be
reported to OSHA within 8 hours, and an in-patient hospitalization,
amputation, or loss of an eye within 24 hours — for every employer,
including partially exempt ones. The case screen shows the deadline
and the reporting routes; it never files the report itself. If facts change (treatment
escalates, days away are later prescribed), the manager
reopens the case, the questions are re-walked, and the log entry is
created or updated — the 300 log must be updated during the 5-year
retention period (1904.33).

For a recordable case the program collects exactly the fields the forms
need (step 7): case number, employee name (or "Privacy Case" where
1904.29(b)(6)–(9) applies), job title, date of injury/onset, where the
event occurred, description of injury/illness, body part, object or
substance that directly harmed the employee, classification (death /
days away / job transfer or restriction / other recordable), day counts (day
counts may be capped at 180, 1904.7(b)(3)(vii)), and injury vs. illness type (injury,
skin disorder, respiratory condition, poisoning, hearing loss,
all other illnesses). The 301-equivalent details (treating physician,
treatment facility, activity before the incident, how the incident
occurred) are captured in the same entry flow.

Sample cases covering recordable (days away; medical treatment beyond
first aid) and not-recordable (first aid only; not work-related) with the
expected decision and why are in `fixtures/clean/incidents.csv`.

Sources: 1904.4–1904.12 (recording criteria),
<https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1904/subpart-C>;
forms and entry rules 1904.29,
<https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1904/subpart-D>;
OSHA forms package — <https://www.osha.gov/recordkeeping/forms>.

## Step 5 — Corrective action: assigned, dated, closed with evidence

From an observation (step 3), a case (step 4), or standalone:

1. Create the action: what must be done, site, owner (a named person),
   due date, and the observation/case it answers. A due date more than
   3650 days ahead is refused by name as a likely wrong year — it would
   never surface as overdue — on creating and on editing alike; that
   horizon is a typo guard, not a regulatory deadline.
2. It appears on the owner's and the manager's lists; when the due date
   passes it surfaces in step 1's overdue list automatically.
3. Closing requires **evidence**: a photo or document (e.g. the guard
   reinstalled, the training sign-in sheet) plus a closing note and who
   verified it. An action cannot be closed with an empty evidence field.
4. If the fix is rejected, the action reopens with the reason recorded;
   the history of assignment, closure attempts, and reopening is kept.

Like inspections, corrective actions are the company's own process; the
program enforces owner + due date + evidence because the manager asked
for that discipline, and invents no regulatory deadline for them.

### Toolbox talks during the week

Before work starts, the manager (or the foreman) holds a short
toolbox talk at the site. On the Toolbox talks screen they choose
the site and the date, and the program lists who is expected — the
site roster hired by that date, excluding anyone whose company's
engagement has already ended. They enter the topic and who
presented it, tick who attended, and the record shows who was
missing by name, so the manager can catch them up before they start
the work the talk covered. The attendance sheet downloads as CSV
for the site file. A late signer is added by correcting the talk
with the reason written; the talk page and the CSV name every
correction with its date and reason, so the changed count never
looks like the original sheet. Topic and frequency are the manager's choices;
the program invents neither. The instruction duty behind the
record is 29 CFR 1926.21(b)(2) —
<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21>.


### Lone worker check-ins during the week

When someone works alone or remote — a night gate, a pump house,
a far corner of the site — the manager schedules the shift on the
Lone worker check-ins screen: who, where, from when to when, the
named contact, and the check-in interval in minutes they agree.
As check-ins come in by phone or radio they are recorded with the
time and who took them. Entering the current moment lists any
missed check-in by worker, due time and contact, so the manager
acts on it at once; the safe return is recorded when the worker
is back. HSE lone-working guidance (pre-agreed intervals of
regular contact, a reliable return-to-base system) is the source,
labelled guidance; it sets no interval, so the manager's entered
interval is the schedule —
<https://www.hse.gov.uk/lone-working/employer/training-supervision-monitoring.htm>.

### Fire watch after hot work

When hot work ends, the manager logs the fire watch on the Fire
watch screen against the hot-work permit: who is watching, when
the work ended, and how many minutes the watch runs — their
adopted period, since 29 CFR 1926.352 requires a fire watch for a
sufficient period and sets no number. Entering the current moment
lists any watch past its until time with no sign-off, so the
manager chases the watcher before the permit can close. During
the watch the watcher records timed checks (clear, or smoke or
fire with a note) on the log, and the sign-off is recorded by
name once the watch is complete and the latest check is clear —
<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352>.

## Step 6 — Month-end: rates and the report

At month-end the manager picks a site (or all sites) and a period. The
program computes from data already entered — no re-typing:

- **Total hours worked** in the period, from the hours imports (step 2).
- **Recordable cases** in the period, by classification, from step 4.
- **TRIR** (total recordable incident rate) and **DART** (days away,
  restricted or transferred rate) using OSHA's formula:

  rate = (number of cases × 200,000) ÷ total hours worked

  where 200,000 is the base for 100 full-time workers
  (40 hours × 50 weeks). TRIR counts all recordable cases; DART counts
  only cases with days away, restriction, or job transfer.

  Source: OSHA forms package, "Calculating Injury and Illness
  Incidence Rates" worksheet —
  <https://www.osha.gov/sites/default/files/OSHA-RK-Forms-Package.pdf>
  (see sources.md, including the flagged disagreement between OSHA
  sources on whether deaths are in the TRIR numerator; the report
  states which numerator it used). If
  hours for the period are missing, the program says which site/period
  has no hours instead of printing a rate over a zero or guessed
  denominator.
- **Open and overdue actions**, inspections done, observations by area —
  the management part of the report.
- The report is printable/exportable (PDF or CSV) with the period, site,
  hours, case counts, and rates on its face, so a reader can check the
  arithmetic.

## Step 7 — Year-end: 300 log, 300A summary, 301 forms, ITA file

For each establishment, for the calendar year:

1. **OSHA 300 Log** — every recordable case as a line, generated from
   step 4 entries: case number, name (or "Privacy Case"), job title,
   date, location, description, classification check, day counts, and
   injury/illness type. The manager reviews and corrects classifications
   before finalising; corrections are logged.
2. **OSHA 300A Summary** — totals by classification, total days away and
   total days restricted/transferred, injury/illness type totals,
   establishment name/address/NAICS, annual average number of employees,
   and total hours worked. A company executive must certify it
   (1904.32(b)(3)–(4)); the program records who certified and when, and
   reminds the manager it must be posted February 1 to April 30 of the
   following year (1904.32(b)(5)–(6)). The 300A is posted even if there
   were no recordable cases (1904.32(b)(2)).
3. **OSHA 301 Injury and Illness Incident Report** (or equivalent) per
   case — employee, physician/facility, and incident details captured in
   step 4, printable per case. An equivalent form (e.g. a workers'
   compensation report with the same information) is acceptable under
   1904.29(a); the program's per-case printout is that equivalent.
4. **ITA electronic submission files** — for establishments required to
   submit under 1904.41 (20–249 employees in an Appendix A to Subpart E
   industry, which includes construction NAICS 23, submit 300A data;
   250+ submit 300A data; 100+ in an Appendix B industry — for
   construction only NAICS 2381 — also submit 300/301 case data), the
   program produces the CSV files in OSHA's Injury Tracking Application
   format as specified in the December 2026 ITA CSV Upload Requirements
   (a 300A summary file, and where required a 300/301 case detail file
   with no employee names or other personally identifiable information)
   for upload at <https://www.osha.gov/injuryreporting>. Submission,
   including the establishment EIN, is due March 2 of the year following
   the record year (1904.41(c)). The program shows the size/industry
   rule and the establishment's inputs and asks the manager to confirm
   coverage — it does not silently decide it.
5. **Retention** — records are kept 5 years following the year they cover
   (1904.33); the 300 log is updated during that period, the 300A and
   301s are not required to be updated. Employee access to records
   follows 1904.35 (employees/representatives) and 1904.40
   (government representatives, within 4 business hours).

Sources: 1904.29–1904.33 and 1904.40–1904.41 (subpart D/E of part 1904,
links above); OSHA forms — <https://www.osha.gov/recordkeeping/forms>;
ITA — <https://www.osha.gov/injuryreporting/ita>.

## The day, in one list

1. Open → overdue actions, undecided cases, today's inspections.
2. Import roster + hours CSVs → all errors at once with line numbers, or
   a clean import with counts.
3. Inspection round → observations with photos → actions or on-the-spot
   closure.
4. Injury/illness → facts once → decision questions → recordable or not,
   with the section that decided it.
5. Corrective action → owner + due date → closed only with evidence.
6. Month-end → hours + cases → TRIR/DART + report that shows its inputs.
7. Year-end → 300 log, certified 300A, 301 per case, ITA CSV for upload.
8. Equipment → register each harness/ladder/item, record pass/fail
   inspections, assign only what is cleared; failed or overdue kit
   is out of service and refused at assignment (README, Equipment
   inspections).
9. Exposure sample → measured value against the limit entered
   from the cited standard → percent of limit; an exceedance
   becomes one corrective action (README, Exposure monitoring).
10. Visitors & contractors → induction confirmed by name before
   entry, host and expected departure entered → sign out at the
   gate; the overdue-on-site list at a moment you enter names who
   should have left and their host (README, Visitors &
   contractors).
11. PPE issue → item issued to a worker with the replacement
    interval you enter → overdue replacements named on the list;
    replacement marks the old issue replaced so nothing counts
    twice (README, PPE issues).
12. Confined-space entry → log it against its issued permit:
   entrants, attendant outside, supervisor, rescue, atmospheric
   readings against limits you enter → record the exit; a reading
   beyond its entered limit refuses the entry (README,
   Confined-space entries).
13. Lockout/tagout → record each lock/tag with the energy source
    and isolation point you enter, who applied it and when →
    release by name; the still-locked list at a moment you enter
    names each lock's age and who applied it (README,
    Lockout/tagout register).
14. First-aid kit → contents list and check interval you enter →
    record each check complete or missing (missing items named);
    overdue, incomplete and never-checked kits are named on the
    list (README, First-aid kits).
15. GFCI / assured grounding → declare the protection route and
    the test interval in months you enter → record each test
    pass or fail (defect named on a fail, item do-not-use);
    overdue, do-not-use and never-tested items are named on
    the list (README, GFCI / assured grounding tests).
16. Crane lift plan → load, radius and chart capacity entered
    from the load chart → percent of chart computed, critical at
    the threshold you enter, over chart refused → write the
    pre-lift checklist items and mark each done or not
    applicable with a reason (pending items block approval and
    completion) → lift director approves → record complete
    (README, Crane lift plans).
17. Excavation → depth and protective system you enter →
    daily competent-person inspection, safe to enter or hazard
    found (evidence named); not-inspected-today and
    do-not-enter excavations are named on the list (README,
    Excavations).
18. Heat reading → schedule bands entered from your heat plan
    (WBGT threshold, work/rest minutes, action) → record the
    WBGT, workload and clothing adjustment as measured → the
    reading takes the highest band at or below its effective
    WBGT, or is named below the lowest band entered (README,
    Heat readings).
19. Scaffold tags → tag each scaffold with its competent
    person and the inspection interval you enter → record
    each inspection pass/fail with findings; a failed
    scaffold is do not use until a later pass, and overdue
    inspections are named (README, Scaffold tags).
20. Emergency drill → evacuation time and headcount totals, then
    the muster count by name at each point you enter → who is
    missing is named, and the named count is checked against the
    drill totals (README, Emergency drills).
21. Weather stop → measured value against the threshold and
    basis you enter from the site plan, comparison direction
    chosen → stopped/resumed times and workers affected;
    threshold met or not, duration and worker-minutes are
    computed, and a stop below its threshold is named
    (README, Weather stoppages).
22. Job hazard analysis → task steps, hazard and control per step →
   named review → sign-off → revise with a reason when the job changes;
   the signed revision stays in the history and the CSV export carries
   one row per step.
23. Emergency card → one live card per site with the assembly
    point and reporting means you enter, named contacts with
    phones, numbers verified by name on a date with the review
    interval you enter → overdue reviews and sites without a
    live card are named on the list (README, Emergency contacts
    & assembly point).
24. Permit board → today's permits grouped active,
    expired-unclosed, not yet started and finished by the
    window entered on each permit → chase the expired-unclosed
    ones by name and close or cancel them on the permits
    screen (README, Permits).
25. Subcontractor orientation → record the session for the crew
    arriving on site (company, date, presenter, topics), add each
    person by name and trade with their acknowledgement chosen
    explicitly, and chase the people the session screen names as
    pending until each acknowledgement is recorded with its date
    and method (README, Subcontractor orientation).
26. Safety walk → management walks the site, findings with a
    named owner, the action agreed and the due date you set →
    close each with evidence or it is named overdue on the list
    (README, Management safety walks).
27. Training matrix → declare each required topic with the
    refresher interval you enter and its basis → every worker
    by topic cell is current, expired or missing from the
    latest training record, with coverage (README, Training
    matrix).
28. Incident follow-up → after an incident, list what still has
    to happen with a named owner and the due date you enter →
    complete each item only with evidence; overdue items are
    named with days past due (README, Incident follow-ups).
29. Visitor induction → record each visitor's induction (host,
    inductor, date, topics, escort chosen explicitly, validity
    in days you enter) with their acknowledgement chosen
    explicitly, and chase the people the list names as pending
    or expired until each acknowledgement is recorded with its
    date and method (README, Visitor inductions).
30. Ladder register → the ladders alone: cleared, do not use
    and inspection due today, do not use first → register a
    ladder with the period you enter, record the competent
    person's inspection (a fail names the defect and tags it
    do not use until a repair pass), chase due ladders and
    recalls by name (README, Ladder register).
31. Scaffold tag cards → print the tag board before the
    shift and put each card at its scaffold access point;
    chase the do-not-use, overdue and not-yet-inspected
    cards by name on the register (README, Scaffold tags).
32. Heat-plan check → for each site, date and shift choose
    water, shade, rest and emergency response ready or not
    ready against your own heat plan → name the corrective
    action for any element not ready and chase the gaps the
    list counts per element (README, Heat-plan checks).
33. Excavation board → at shift start, every excavation in one
    state for today: do-not-enter first with the hazard named,
    then awaiting today's competent-person inspection with days
    waited, then cleared today → record today's inspection from
    the board (README, Excavation inspection board).
34. Confined-space entry board → before the shift and at handover
    read who is inside now, which attendants are on duty and
    which spaces are occupied → chase any entry open past its
    entered permit end by name and record its exit on the entry
    screen (README, Confined-space entries).
35. Chemical storage board → walk each storage place with the
    board: present chemicals by site and place, SDS-missing
    named, quantity totals per entered unit → attach the missing
    SDS files and correct quantities on the chemicals screen
    until no place names an SDS missing (README, Chemical
    storage board).
36. SDS access board → at shift start, walk each SDS access
    point: present chemicals, SDS on file and missing named,
    on-file share and oldest entered revision → attach missing
    SDS files and enter missing access points on the chemicals
    screen until no point names a gap (README, SDS access board).
37. Fall protection board → at shift start, every
    work-at-height area in one state for today: not ready
    first with the findings named, then overdue, check due
    today and never checked, then ready → record the
    readiness check from the board and chase the not-ready
    areas before work at height starts (README, Fall
    protection board).
38. Electrical board → register each distribution panel,
    temporary supply and generator with the inspection interval
    in days you enter and its basis → record inspections pass or
    fail (a fail names the defect and tags it do-not-use until a
    later pass) and chase the overdue, due-today and
    never-inspected installations the board names (README,
    Electrical inspection board).
39. Visitor board → at handover and before any evacuation
    drill read who is on site per site at the moment you
    enter, chase the overdue entries by host, and sign people
    out on their entry screens so the board moves (README,
    Visitor board).
40. Gate log board → pick the day and read its gate
    movements: entries, departures, carried in, still on site
    at the end of the day, per site → sign out or correct on
    the visitors screen anyone still named on site who has
    left (README, Gate log board).
41. Tool board → register each hand and power tool with its
    serial and the inspection interval in days you enter and
    its basis → record inspections pass or fail with the guard
    state as found (a fail names the defect and tags it
    do-not-use until a later pass; a pass with a missing guard
    is refused) and chase the overdue, due-today and
    never-inspected tools the board names (README, Tool
    inspection board).
42. Container label board → walk each work area with the board:
    present chemicals, hazard wording entered and missing named
    → check the containers themselves are labeled, tagged, or
    marked, and correct the entered wording on the chemicals
    screen until no area names a gap (README, Container label
    board).
43. Induction board → each morning read who is still pending
    acknowledgement per site at the date you enter, chase the
    pending and expired inductions by host, and enter an
    expiring-within window in days to name the in-date records
    about to lapse (README, Induction board).
44. Muster roll board → pick the day and read each site's
    latest drill muster: expected, accounted, missing by
    name, unnamed gap and overdue next drill → chase the
    named missing and the sites without a drill, recording
    everything on the drills screen (README, Emergency
    drills).
45. Orientation board → each morning read who still owes an
    acknowledgement across every subcontractor crew at the
    date you enter, chase the pending by company, enter a
    waiting-over window in days to name the longest-waiting,
    and record late acknowledgements on the session screens
    (README, Orientation board).
46. Drill board → read the latest live drill per site at the
    date you enter: which sites are overdue, due today, or in
    date by the cadence entered for each drill, which sites
    have no live drill, and the open and overdue findings to
    chase (README, Emergency drills).
47. Safety walk board → pick the day and read each site's walks
    and findings: open, closed, overdue past the due date set on
    the walk, oldest overdue and its owners → chase the named
    owners and the sites without a walk, recording everything on
    the safety walks screen (README, Management safety walks).
48. Committee board → read the latest live safety committee
    meeting per site at the date you enter: which sites are
    overdue, due today, or in date by the cadence entered for
    each meeting, the attendance share, which sites have no
    live meeting, and the open and overdue decisions to chase
    (README, Safety committee meetings).
49. Lone worker board → read who is out alone at the moment
    you enter: ended, not returned first, then missed
    check-ins with the contact to chase, and record check-ins
    and safe returns on the register screen until nobody is
    overdue (README, Lone and remote worker check-ins).
50. Exposure board → pick the day and read each site's samples
    over, at, and under the limit entered on each sample, the
    highest percent named, and the over-limit samples still
    without a corrective action → chase those and the sites
    without a sample, recording everything on the exposure
    monitoring screen (README, Exposure monitoring).
51. JHA board → pick the day and read each site's job
    hazard analyses: draft, reviewed and signed, overdue
    review past the date entered for each analysis, the
    oldest overdue by name, and the sites without a live
    analysis → chase those and record everything on the
    JHA screens (README, Job hazard analyses).
52. PPE board → read live PPE issues per site at the date you
    enter: overdue, due today, and in date by the replacement
    interval entered for each issue, the not-overdue share, the
    oldest overdue due date, and the workers to chase by name,
    recording replacements on the PPE screens (README, PPE
    issues).
53. Lockout/tagout board → enter the moment and read each site's
    still-locked locks, the oldest named with its age and who
    applied it, and the released share → chase the oldest locks,
    recording releases on the lockout/tagout register screen
    (README, Lockout/tagout register).
54. Fire-watch board → enter the moment and read each site's
    watches watching, overdue, and completed, the oldest
    overdue watcher to call, and chase sign-offs on the
    fire-watch screen (README, Fire watch).
55. Toolbox board → enter the date and the cadence in days you
    work to and read each site's latest talk, next due date, and
    attendance share → chase the overdue and no-talk sites,
    recording talks on the Toolbox talks screen (README, Toolbox
    talks).
56. Scaffold board → pick the day and read each site's
    scaffolds: in service, due today, overdue, do not use and
    never inspected by the interval entered for each scaffold,
    the oldest overdue by tag, and the sites without a live
    scaffold → chase those and record everything on the
    scaffold screens (README, Scaffold tags).
57. First-aid board → read live first-aid kits per site at
    the date you enter: overdue, due today, and in date by
    the check interval entered for each kit, the incomplete
    and never-checked kits, the not-overdue share, and the
    responsible people to chase by name, recording checks on
    the first-aid screens (README, First-aid kits).
58. GFCI board → enter the date and read each site's live
    GFCI and assured-grounding items overdue, due today, and
    in date, the do-not-use and never-tested items, and the
    oldest overdue item to chase, recording tests on the
    GFCI screens (README, GFCI / assured grounding tests).
59. Ladder board → enter the date and read each site's ladders
    cleared, overdue, due before use, do not use, and never
    inspected, the oldest overdue named and any recall →
    chase those, recording inspections on the Ladders screen
    (README, Ladder register).
60. Heat board → enter the moment and read each site's live
    WBGT readings in a band and below the lowest band entered,
    the in-band share, and the latest reading's work/rest →
    chase the sites with no live reading, recording readings
    and bands on the heat screens (README, Heat readings).
61. Hazard board → enter the date and the open-age days you work
    to and read each site's near-miss and hazard reports: open,
    converted and the converted share, the oldest open report to
    chase, and the open reports with no immediate action,
    recording and converting on the hazard screens (README,
    Near misses and hazard reports).
62. Weather board → enter the moment and read each site's
    weather stops: threshold met and not met by the entered
    threshold, still stopped and resumed, stopped and
    worker-minutes up to that moment, and the oldest still
    stop to chase, recording resumes on the weather stoppage
    screens (README, Weather stoppages).
63. Action board → read corrective actions per site at the
    date you enter: open overdue, due today, and upcoming,
    closed on time or late, the closed share, and the owners
    to chase by name, recording everything on the action
    screens (README, Near misses & hazards).
64. Lift board → enter the date and read each site's crane
    lift plans: planned, approved and completed then, critical
    by the threshold entered for each plan, above 75 percent
    of chart, past planned date with the oldest named, and
    pending checklist items → chase those and record
    everything on the lift screens (README, Crane lift plans).
65. Training board → enter the date and alert horizon and read
    each site's live training records expired, trigger-due,
    expiring, and current, and the oldest expired record to
    chase, importing or withdrawing records on the Training
    screen (README, Training).
66. Emergency board → enter the date and read each site's live
    emergency card: overdue, due today or in date by its entered
    interval, the not-overdue share, live contacts and the
    earliest due card → chase the sites with no live card or an
    overdue review, re-verifying on the emergency screens
    (README, Emergency contacts & assembly point).
67. Heat-plan board → enter the date and read each site's
    heat-plan checks: all-ready, with gaps per element, the
    all-ready share, and the latest check's gaps to chase,
    recording everything on the heat-plan screens (README,
    Heat-plan checks).
68. Equipment board → enter the date and read each site's live
    equipment cleared, overdue, due before use, out of service,
    and never inspected, the cleared share, assigned items and
    recalls, and the oldest overdue item to chase, recording
    inspections on the equipment screens (README, Equipment
    inspections).
69. Worker board → enter the date and read each site's roster
    hired by then: with a company or none, employee and
    subcontractor counts, the company share, and the latest hire
    → chase missing hire dates and unassigned workers, recording
    everything on the worker screens (README, Companies).
70. Plan board → enter the date and read each site's plan
    occurrences due by then: completed on time or late, open
    overdue or due today, missed, cancelled, and upcoming,
    with the completion share and owners overdue to chase,
    recording everything on the plan screens (README,
    Inspection plan).
71. Follow-up board → enter the date and read each site's live
    incident follow-ups open overdue, due today, or upcoming
    against their entered due dates, done with evidence by then,
    the done share, and the oldest overdue item → chase the
    overdue owners, completing items with evidence on the
    follow-up screens (README, Incident follow-ups).
72. Inspection board → enter the date and read each site's
    inspection rounds: done, planned past its date or due
    today, the done share, open observations and the oldest
    open one → chase the planned rounds past their date,
    recording everything on the inspection screens (README,
    Inspection plan).
73. Case board → enter the date and read each site's live,
    recordable and DART cases, G/H/I/J and K/L, the DART
    share, and the oldest undecided case to decide, deciding
    or withdrawing cases on the case screens (README,
    Injuries & illnesses).
74. Hours board → enter the date and read each site's counted
    hours: complete periods, distinct workers, share of the
    counted hours and periods still in progress, correcting
    everything on the Hours screen (README, Heat-plan checks).
75. Year board → enter the year and read each site's 300A
    summary: certified, draft, or missing, and the certified
    share → chase the missing and draft sites, certifying on
    the 300A screens (README, Year-end).
76. Company board → enter the date and read each company
    active or engagement ended by then, its currently assigned
    workers hired by then, their sites and share, and any ended
    company still carrying workers → reassign or reopen it on
    the companies screens (README, Companies and
    subcontractors).
77. Issued-reports board → enter the date and read each report
    kind issued by then: standing, superseded, and withdrawn
    versions with the standing share and latest standing period
    → chase kinds with nothing standing, issuing and withdrawing
    on the report screens (README, Month-end).
78. Site board → enter the date and read each establishment:
    operating, closed with its reason, or not yet opened, the
    identity fields still blank, and the complete-identity
    share → fill the gaps on the Sites screens (README,
    Sites).
79. Import board → enter the date and read each kind's import
    batches: applied by then, standing or reversed by then, the
    standing rows and latest standing file, and the standing
    share → reverse a wrong batch or import the corrected file
    on the Import screen (README, Import).
80. Corrections board → enter the date and read each record
    kind's corrections recorded by then, the records they
    touch (a record id typed respelled counts once), the
    kind's share and the latest correction, with
    later and undated corrections apart → chase kinds with
    heavy correction traffic on their register screens
    (README, Corrections).
81. Manager board → enter the date and read who was in
    post then and for how many days, the completed tenures
    and coverage since the first manager started → record
    handovers in Settings (README, Safety manager).
82. Pending-import board → enter the date and read each import
    kind's waiting uploads: held, settled, the held share, and
    the oldest held file with its days waiting → confirm the
    valid rows or fix and re-upload on the Import screen
    (README, Import).
83. Evidence board → enter the date and read each site's
    photo coverage on live observations and evidence share
    on closed actions, and the oldest observation without a
    photo → add photos and closing evidence on the inspection
    and action screens (README, Inspection plan).
84. ITA board → enter the year and read each establishment's
    ITA file readiness: ready or not ready, summary state,
    recordable cases, and the first problem named → fix the
    named problem on the site, 300A, or case screen (README,
    Who must submit).
85. Readings board → enter the date and read each substance's
    atmospheric readings tested by then, entries covered,
    share, smallest margin to the entered limit, and the
    latest reading → record the next entry on the
    confined-entries screen (README, Confined-space entries).
86. JHA history board → enter the date and read each event
    type's revision-history events dated by then, analyses
    touched, share, and the latest event named → record,
    review, sign, revise, withdraw or restore the next
    analysis on the JHA screens (README, Job hazard analyses).
87. Decision board → enter the date and read each site's
    recorded keep/amend/withdraw decisions for spawned actions
    decided by then, the keep share and the latest decision,
    with later decisions apart → correct a wrong decision on
    the round's spawned actions screen (README, Inspection
    rounds).
88. Permit events board → enter the date and read each
    event type's finish events dated by then, permits
    touched, share, and the latest event named → close or
    cancel the next permit on the permits screen (README,
    Permits).
89. Matrix board → enter the date and read each live required
    topic: workers current, expired, or missing on your
    entered interval, with the coverage share and the oldest
    expired cell → correct requirements or record training on
    the matrix and Training screens (README, Training
    matrix).
90. Owner board → enter the date and read each named
    owner's actions across every site: open overdue, due
    today, upcoming, closed on time or late, and the oldest
    overdue named → chase owners on the action screens
    (README, Actions).
91. Committee decisions board → enter the date and read
    each owner's committee decisions: converted, never
    converted, closed, open, overdue, the closed share and
    the oldest open decision → convert or close decisions on
    the committee and action screens (README, Safety
    committee meetings).
92. Custody board → enter the date and read each worker's
    equipment assignments started by then, held then,
    returned by then and the returned share, and the
    longest-held item → assign or return items on the
    equipment screen (README, Equipment register).
93. Action history board → enter the date and read each
    event type's corrective-action history events dated by
    then, actions touched, share, and the latest event named
    → assign, close, reopen, withdraw or restore the next
    action on the action screens (README, Near misses &
    hazards).
94. Severity board → enter the date and read each severity
    label as recorded: live, open, and closed observations,
    the closed share, and the oldest open observation →
    close or withdraw observations on the inspection
    screens (README, Inspection rounds).
95. Exposure history board → enter the date and read each
    event type's sample history events dated by then,
    samples touched, share, and the latest event named →
    convert, correct, withdraw or restore the next sample on
    the exposure screens (README, Exposure monitoring).
96. Presenter board → enter the date and read each
    presenter's toolbox talks: live, withdrawn, after the
    date, attendance present/expected and share, sites
    covered, and the latest live talk → record or correct
    talks on the toolbox screens (README, Toolbox talks).
97. Priority board → enter the date and read each priority
    wording as recorded: live, open, closed, and overdue
    findings, the closed share, and the oldest open finding
    → record or close findings on the safety walks screen
    (README, Management safety walks).
98. Attendee board → enter the date and read each committee
    attendee's listed meetings of live committees held by
    then, present and absent, the attendance share, sites,
    and the latest counted meeting → record attendees or
    withdraw or restore meetings on the committee screens
    (README, Safety committee meetings).
99. Reporter board → enter the date and read each
    reporter's near-miss and hazard reports: live by kind,
    converted and open, the converted share, sites covered,
    and the oldest open report → record, convert, withdraw
    or restore reports on the hazard screens (README, Near
    misses and hazard reports).
100. Attendance board → enter the date and read each
    worker's toolbox attendance: expected, present, absent
    and share, withdrawn and after-date apart, and the
    latest live expected talk → record or correct talks on
    the toolbox screens (README, Toolbox talks).
101. Contact board → enter the date and read each emergency
    contact role as recorded: live and withdrawn contacts,
    the live share, sites covered, and the latest live
    contact → add or withdraw contacts on the emergency
    card screen (README, Emergency contacts & assembly point).
102. Issuer board → enter the date and read each issuer's
    issued reports as recorded: issued, standing, superseded,
    withdrawn, the standing share, kinds touched, and the
    latest standing report → issue, supersede, or withdraw
    reports on the report screens (README, Month-end).
103. Conductor board → enter the date and read each
    conductor's emergency drills: live, withdrawn and
    after-date apart, expected and accounted and share,
    findings and conversions, and the latest live drill
    → record, withdraw or restore drills on the drills
    screens (README, Emergency drills).
104. Host board → enter the date and read each host's
    visitor and contractor entries: live by kind, departed
    and on site, the departed share, sites covered, and the
    oldest entry still on site → record, sign out, reopen,
    correct, withdraw or restore entries on the visitors
    screens (README, Visitors & contractors).
105. Muster point board → enter the date and read each
    muster point's named muster across live drills held by
    then: named, accounted, missing and share, drills and
    sites, and the latest live drill → record, correct,
    withdraw or restore drills and muster entries on the
    drills screen (README, Emergency drills).
106. Inspector board → enter the date and read each
    inspector's equipment inspections as recorded: live,
    pass, fail, voided and after-date apart, the pass share,
    items and sites, and the latest live inspection
    → record or void inspections on the equipment screen
    (README, Equipment inspections).
107. Observer board → enter the date and read each observer's
    inspection observations as recorded: live, open and
    closed, the closed share, sites touched, and the oldest
    open observation → record, close, reopen or withdraw
    observations on the inspection screens (README,
    Inspection plan).
108. Tester board → enter the date and read each tester's
    GFCI and assured-grounding tests as recorded: live split
    pass and fail, the pass share, items and sites, and the
    latest live test → record, withdraw or restore tests on
    the GFCI screens (README, GFCI / assured grounding
    tests).
109. Verifier board → enter the date and read each
    verifier's standing verified closures: on time and
    late against each entered due date, the on-time share,
    sites and owners touched, and the latest verified
    closure → close, reopen, withdraw or restore actions
    on the action screens (README, Actions).
110. Sampler board → enter the date and read each sampler's
    exposure samples as recorded: live over, at and under
    the entered limit and share, agents and sites, the
    highest percent of limit, over-limit samples without an
    action, and the latest live sample → record, convert,
    correct, withdraw or restore samples on the exposure
    screen (README, Exposure monitoring).
111. Trainer board → enter the date and alert horizon and
    read each trainer's training records as recorded: live,
    expired, trigger-due, expiring and current, the in-date
    share, topics and workers, and the oldest expired record
    → import, withdraw or restore records on the training
    screens (README, Training).
112. Lock owner board → enter the moment and read each lock
    owner's locks and tags as recorded: live split still
    locked and released, the released share, equipment and
    sites, and the oldest still-locked lock → record, release,
    reopen, withdraw or restore entries on the lockout/tagout
    screens (README, Lockout/tagout).
113. Scaffold competent person board → enter the date and
    read each competent person's scaffold inspections as
    recorded: live split pass and fail, the pass share,
    scaffolds and sites, and the latest live inspection
    → record, withdraw or restore inspections on the
    scaffold screens (README, Scaffold tags).
114. Operator board → enter the date and read each
    operator's crane lift plans as recorded: live by
    status, critical and above 75 percent of chart, past
    planned date with the oldest named, pending checklist
    items, cranes and sites, the highest percent of chart,
    and the completed share → plan, approve, check,
    complete, correct, withdraw or restore plans on the
    lift screens (README, Crane lift plans).
115. Kit checker board → enter the date and read each
    checker's first-aid kit checks as recorded: live split
    complete and missing, the complete share, kits and
    sites, and the latest live check → record, withdraw or
    restore checks and kits on the first-aid screens
    (README, First-aid kits).
116. Walker board → enter the date and read each walker's
    safety walks as recorded: live walks, findings open,
    closed and overdue, the closed share, sites and areas,
    the latest live walk, and the oldest open finding →
    record, close, reopen, withdraw or restore walks and
    findings on the safety walks screens (README,
    Management safety walks).
117. Preparer board → enter the date and read each
    preparer's job hazard analyses as recorded: live split
    draft, reviewed and signed, overdue review and due
    today, the signed share, sites and steps, and the
    oldest overdue and latest live analysis → create, step,
    review, sign, revise, withdraw or restore analyses on
    the JHA screens (README, Job hazard analyses).
118. Measurer board → enter the moment and read each
    measurer's WBGT readings as recorded: live split in a
    band and below the lowest band entered or no band
    entered, the in-band share, sites and areas, the
    highest live effective WBGT per unit, and the latest
    live reading → record, correct, withdraw or restore
    readings and bands on the heat screens (README, Heat
    readings).
119. Fall checker board → enter the date and read each
    checker's fall-area readiness checks as recorded: live
    split ready and not ready, the ready share, areas and
    sites, and the latest live check → record, withdraw or
    restore checks and areas on the fall protection screens
    (README, Fall protection board).
120. Submitter board → enter the date and read each
    submitter's submitted inspection rounds as recorded: live
    split awaiting review, returned and superseded, the
    returned share, sites and areas, the latest live
    submission, and the oldest awaiting one → submit, return,
    recall a return, resubmit or withdraw rounds on the
    inspections screens (README, Inspection plan). A submitter
    name typed wrong is corrected on the round page with a
    written reason; the review state and submitted date stand,
    and the old spelling stays named in the corrections history.
121. Excavation competent board → enter the date and read
    each competent person's daily excavation inspections as
    recorded: live split safe to enter and hazard found, the
    safe share, excavations and sites, and the latest live
    inspection → record, withdraw or restore inspections and
    excavations on the excavation screens (README,
    Excavations).
122. Counter board → enter the date and read each counter's
    named muster as recorded: live named split accounted
    and missing with the missing people named, the accounted
    share, drills, sites and muster points, and the latest
    live drill → record, correct, withdraw or restore drills
    and muster entries on the drills screens (README,
    Emergency drills).
123. Decider board → enter the moment and read each
    decider's weather stops as recorded: live split
    threshold met and not met, still stopped and resumed,
    stopped minutes and worker-minutes, the threshold-met
    share, sites, and the oldest still and latest live
    stop → record, resume, withdraw or restore stops on
    the weather screens (README, Weather stoppages).
124. Electrical inspector board → enter the date and read
    each inspector's electrical inspections as recorded: live
    split pass and fail, the pass share, installations and
    sites, and the latest live inspection → record, withdraw
    or restore inspections and installations on the
    electrical screens (README, Electrical inspection board).
125. Lift director board → enter the date and read each
    lift director's crane lift plans as recorded: live
    approved split approved and completed, critical and
    above 75 percent of chart, past planned date with the
    oldest named, pending checklist items, cranes, sites
    and operators, the highest percent of chart, and the
    completed share → plan, approve, check, complete,
    correct, withdraw or restore plans on the lift screens
    (README, Crane lift plans).
126. Heat-plan checker board → enter the date and read each
    checker's heat-plan checks as recorded: live split
    all-ready and with gaps, the gap count per element, the
    all-ready share, sites and shifts, and the latest live
    check → record, correct, withdraw or restore checks on
    the heat-plan screens (README, Heat-plan checks).
127. Inductor board → enter the date and read each
    inductor's visitor inductions as recorded: live split
    pending acknowledgement, expired, expires today, and in
    date, the in-date share, visitors, sites and hosts, the
    latest live induction, and the oldest pending one →
    record, correct, withdraw or restore records on the
    visitor inductions screen (README, Induction board).
128. Completer board → enter the date and read each
    completer's inspection-plan completions as recorded:
    live split on time and late, the on-time share, sites
    and areas, late days, and the latest live completion →
    complete or reopen occurrences on the plan screens
    (README, Inspection plan).
129. Attendant board → enter the date and read each
    attendant's confined-space entries as recorded: live
    split inside now, open past permit end, and closed, the
    closed share, spaces, sites, supervisors and entrants,
    the latest live entry, and the oldest open one →
    record an exit, reopen, withdraw or restore entries on
    the confined-space entry screens (README,
    Confined-space entries).
130. Air tester board → enter the date and read each air
    tester's atmospheric readings as recorded: live split
    at_least/at_most, the share, entries and substances,
    the smallest margin, and the latest live reading →
    record, withdraw or restore entries on the
    confined-entries screen (README, Confined-space
    entries).
131. Receiver board → enter the moment and read each
    receiver's lone-worker check-ins as recorded: live split
    taken as the shift's named contact and taken for another
    contact, the share of all live check-ins, workers, sites,
    shifts and methods, and the latest live check-in → record
    check-ins, or withdraw or restore shifts, on the lone
    worker screens (README, Lone worker check-ins).
132. Fire-watch checker board → enter the moment and read
    each checker's timed fire-watch checks as recorded: live
    split clear and smoke_or_fire, the clear share, watches
    and sites, and the latest live check → record, correct,
    withdraw or restore checks and watches on the fire-watch
    screens (README, Hot-work fire watch).
133. Entry supervisor board → enter the date and read each
    entry supervisor's confined-space entries as recorded:
    live split inside now, open past permit end, and closed,
    the closed share, spaces, sites, attendants, entrants and
    rescue services, the latest live entry, and the oldest
    open one → record an exit, reopen, withdraw or restore
    entries on the confined-space entry screens (README,
    Confined-space entries).
134. Lock releaser board → enter the moment and read each
    releaser's lockout/tagout releases as recorded: live
    split own lock and someone else's lock, the own-lock
    share, equipment, sites and lock owners, and the latest
    live release → release, reopen, withdraw or restore
    entries on the lockout/tagout screens (README,
    Lockout/tagout).
135. Follow-up doer board → enter the date and read each
    doer's incident follow-ups as recorded: live done split
    on time and late, the on-time share, sites, incidents
    and owners, and the latest live done item → complete,
    reopen, withdraw or restore items on the incident
    follow-up screens (README, Incident follow-ups).
136. Returner board → enter the date and read each
    returner's returned inspection rounds as recorded: live
    split still returned and superseded, the still-returned
    share, sites, areas and submitters, the latest live
    return, and the oldest still returned round → return,
    recall a return, resubmit or withdraw rounds on the
    inspections screens (README, Inspection plan).
137. Finding closer board → enter the date and read each
    closer's safety-walk finding closures as recorded: live
    split on time and late, the on-time share, sites, owners
    and priorities, late days, and the latest live closure →
    close or reopen findings on the safety-walk screens
    (README, Management safety walks).
138. Exit recorder board → enter the date and read each
    recorder's confined-space exits as recorded: live split
    within window and after permit end, the within-window
    share, spaces, sites, attendants, supervisors and
    entrants, and the latest live exit → record, reopen,
    withdraw or restore exits on the confined-space entry
    screens (README, Confined-space entries).
139. Reviser board → enter the date and read each
    reviser's job hazard analysis revisions as recorded:
    live split signed again and still open, the
    signed-again share, sites and analyses, and the latest
    live revision → revise, review, sign, withdraw or
    restore analyses on the JHA screens (README, Job hazard
    analyses).
140. Certifier board → enter the date and read each
    certifier's Form 300A certifications as recorded: live
    certifications by then, the share of live, sites, years
    and titles, and the latest live certification → certify,
    clear or correct a summary on the 300A screen (README,
    Form 300A).
141. Departure recorder board → enter the date and read each
    recorder's visitor sign-outs as recorded: live split
    on/before and after the expected departure entered for
    that visit, the on-time share, sites, hosts and people,
    and the latest live departure → sign out, reopen,
    withdraw or restore entries on the visitors screens
    (README, Visitors & contractors).
142. Watcher board → enter the moment and read each
    watcher's hot-work fire watches as recorded: live split
    completed, watching and overdue, the completed share,
    sites, permits and sign-off names, the latest live
    watch and the oldest overdue watch → log, sign off,
    correct, withdraw or restore watches on the fire-watch
    screens (README, Hot-work fire watch).
143. Signer board → enter the date and read each signer's
    job hazard analysis signings as recorded: live split
    still current and superseded, the current share, sites
    and analyses, and the latest live signing → sign,
    revise, withdraw or restore analyses on the JHA screens
    (README, Job hazard analyses).
144. Reviewer board → enter the date and read each
    reviewer's job hazard analysis reviews as recorded:
    live split signed and awaiting sign-off, the signed
    share, sites and analyses, and the latest live review
    → review, sign, withdraw or restore analyses on the
    JHA screens (README, Job hazard analyses).
145. Induction confirmer board → enter the date and read each
    confirmer's visitor gate entries as recorded: live split
    departed by then and still on site, the departed share,
    sites, hosts and people, and the latest live entry →
    sign out, reopen, withdraw or restore entries on the
    visitors screens (README, Visitors & contractors).
146. Organisation board → enter the date and read each
    organisation's visitor inductions as recorded: live
    split pending acknowledgement, expired, expires today
    and in date, escorted and unescorted, the in-date
    share, visitors, sites, hosts and inductors, and the
    latest live induction → record, correct, withdraw or
    restore inductions on the visitor inductions screen
    (README, Visitor inductions).
147. Crane board → enter the date and read each crane's
    lift plans as recorded: live split planned, approved and
    completed, critical and above 75 percent of chart, past
    planned date with the oldest named, pending checklist
    items, operators and sites, the highest percent of chart
    and the completed share → plan, approve, check, complete,
    withdraw or restore plans on the lift screens (README,
    Crane lift plans).
148. Chair board → enter the date and read each chair's
    safety committee meetings as recorded: live meetings,
    sites, attendees listed, present and absent, the
    attendance share, and decisions converted, closed, open
    and overdue with the closed share, the latest live
    meeting and the oldest open decision → record, withdraw
    or restore meetings, add attendees or decisions, convert
    a decision or close its action on the committee and
    action screens (README, Safety committee meetings).
149. PPE item board → enter the date and read each item's
    PPE issues as recorded: live split overdue, due today
    and in date, the not-overdue share, workers, sites,
    issuers and specifications, and the latest live issue
    → issue, replace, return, withdraw or restore items on
    the PPE screens (README, PPE issues).
150. Treatment facility board → enter the date and read
    each treatment facility's incident cases as recorded:
    live split treated in ER, inpatient and neither, the
    ER share, sites and case types, and the latest live
    case → record, edit, withdraw or restore cases on the
    case screens (README, recording).
151. Agent board → enter the date and read each agent's
    exposure samples as recorded: live split over, at and
    under the limit entered on each sample, the over share,
    samplers, sites and task areas, the highest percent of
    limit, over-limit samples without a linked corrective
    action, and the latest live sample → record, convert,
    correct, withdraw or restore samples on the exposure
    screen (README, Exposure monitoring).
152. Location board → enter the date and read each
    location's inspection observations as recorded: live,
    open and closed, the closed share, sites, observers and
    severity labels, the oldest open and latest live
    observation → record, close, reopen or withdraw
    observations on the inspection screens (README,
    Inspection plan).
153. Topic board → enter the date and read each topic's
    toolbox talks as recorded: live talks, attendance
    present and expected with the share, sites and
    presenters covered, and the latest live talk → record,
    correct, withdraw or restore talks on the toolbox
    screens (README, Toolbox talks).
154. Equipment kind board → enter the date and read each
    kind's equipment items as recorded: live split cleared,
    overdue, due before use, out of service and never
    inspected, the cleared share, sites and inspectors,
    assigned and recall, and the oldest overdue item
    → record inspections, assign, return, correct, retire
    or restore items on the equipment screens (README,
    Equipment inspections).
155. Scenario board → enter the date and read each
    scenario's emergency drills as recorded: live split
    fully accounted and with missing, expected and
    accounted headcounts, the accounted share, sites,
    kinds and conductors, and the latest live drill →
    record, correct, withdraw or restore drills on the
    drills screen (README, Emergency drills).
156. Assembly point board → enter the date and read each
    assembly point's emergency drills as recorded: live
    fully accounted and with missing, expected, accounted
    and missing with the accounted share, sites, kinds,
    conductors and scenarios, the latest live drill, and
    the fastest live evacuation time → record, correct,
    withdraw or restore drills on the drills screens
    (README, Emergency drills).
