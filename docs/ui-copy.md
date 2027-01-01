# Siteward — screen wording

Exact plain-language wording for every message in the safety manager's
day (`docs/user-day.md`). The screens use
this text as written; `{braces}` are placeholders filled with the
record's own values. Each entry gives **when** it appears, the **exact
text**, and the **next step** offered on the same screen.

Standing rules for all wording:

- Nothing is preselected where the user must choose. A choice screen
  with no answer yet says so and does not continue.
- A result always states counts: read, added, updated, unchanged,
  rejected. "Saved", "imported", "closed", and "generated" appear only
  when that thing actually happened, to named records.
- When nothing happened, the text says nothing happened, in those
  words: "Nothing was imported." / "Nothing was saved." The words
  "success", "successful", "applied", and "done" never describe a
  result in which zero records changed.
- Every refusal names the record or line, what is wrong, what did
  **not** change, and the next step. No message blames the user.
- Arabic and English names and text are shown exactly as entered or
  imported, character for character.
- Every create, import, assign, close, decide, and certify action has
  a screen path to undo or correct it (§11). Confirmation wording
  names the consequences before anything changes.

## 1. First run: choices with nothing preselected

### 1.1 Country / recordkeeping regime

**When:** first run, before any other setup. No option is selected.

> **Choose the recordkeeping rules for this company**
>
> Siteward keeps injury and illness records under one country's rules.
> Choose the rules that apply to you. Nothing is selected yet, and
> Siteward will not guess.
>
> ○ United States — OSHA 29 CFR 1904
>
> [Continue] — disabled until a choice is made.

**Next step:** choosing enables Continue. If Continue is somehow
submitted with no choice:

> No rules were chosen, so nothing was saved. Choose the
> recordkeeping rules, then continue.

### 1.2 Import date format

**When:** first run, after the regime. No option is selected.

> **How are dates written in your files?**
>
> Slash dates can mean two different days. `05/01/2026` is 5 January
> 2026 read day-first, and 1 May 2026 read month-first. Choose how
> your files write slash dates. Siteward reads every slash date this
> way and never switches. Dates written `2026-01-05` (year first) are
> always accepted.
>
> ○ Day-first — `DD/MM/YYYY` (`05/01/2026` = 5 January 2026)
> ○ Month-first — `MM/DD/YYYY` (`05/01/2026` = 1 May 2026)
>
> [Continue] — disabled until a choice is made.

**Next step:** the chosen format is shown by name in Settings and on
every import screen: "Slash dates in this file will be read
day-first (DD/MM/YYYY), as chosen in Settings."

### 1.3 Hours grain

**When:** first run or first hours import, whichever comes first. No
option is selected.

> **How do you record hours worked?**
>
> Hours are the denominator of every injury rate, so Siteward needs
> to know what one row of your hours file means.
>
> ○ One row per worker per period
> ○ One row per site per month
>
> [Continue] — disabled until a choice is made.

### 1.4 TRIR numerator

**When:** first run. No option is selected. (OSHA's own sources
differ: the forms-package worksheet counts H+I+J; an OSHA enforcement
directive counts G+H+I+J including deaths. The manager chooses, and
every report labels the choice.)

> **Which cases count in your TRIR?**
>
> OSHA publications differ on whether deaths are counted in the
> total recordable incident rate (TRIR). Choose the counting rule
> your company reports by. Every rate report will state this choice
> in words, and deaths are always shown as their own count either
> way.
>
> ○ H + I + J — days-away, restriction/transfer, and other
>   recordable cases; deaths shown separately, not in the rate
> ○ G + H + I + J — all recordable cases including deaths
>
> [Continue] — disabled until a choice is made.

**Next step:** reports carry the line in §8.2 verbatim.

### 1.5 Settings summary after first run

**When:** setup complete; also the Settings screen at any time.

> **Settings you chose**
>
> Recordkeeping rules: United States — OSHA 29 CFR 1904
> Slash dates in imports: read day-first (DD/MM/YYYY)
> Hours file: one row per worker per period
> TRIR numerator: H + I + J (deaths shown separately)
>
> [Change a setting]

Changing any of these follows §11.1.

## 2. Establishments and company details: asked, not assumed

### 2.1 Create an establishment

**When:** manager adds a site. Every field starts empty; the
own-establishment question starts unanswered.

> **Add an establishment (site)**
>
> OSHA records are kept per establishment. Enter this site's own
> details; Siteward does not fill them in from another site.
>
> Establishment name: [            ]
> Street address: [            ]
> City: [            ]  State: [  ]  ZIP: [       ]
> NAICS code (6 digits): [      ]
> Industry description: [            ]
>
> Is this site its own establishment for recordkeeping?
> ○ Yes — it keeps its own 300 Log and 300A Summary
> ○ No — its records belong to another establishment: [choose]
>
> [Save establishment]  [Cancel — nothing is saved]

### 2.2 Establishment refused: missing or invalid details

**When:** Save pressed with an empty or invalid field. All problems
listed at once; nothing saved.

> **This establishment was not saved.**
>
> - NAICS code is empty. Enter the 6-digit NAICS code for this site.
> - ZIP code is empty.
> - "Own establishment for recordkeeping" is not answered. Choose
>   Yes or No.
>
> Nothing was saved. Fill in the fields above and save again.

Field wordings: "Establishment name is empty." / "Street address is
empty." / "City is empty." / "State is empty." / "Industry
description is empty." / "NAICS code `{value}` is not 6 digits." /
"ZIP code `{value}` is not 5 or 9 digits." / "An establishment named
`{name}` already exists. Use a different name, or open the existing
establishment to correct it."

### 2.3 Establishment saved

> Establishment saved: **{name}**, {street}, {city}, {state} {zip}.
> NAICS {naics} — {industry}. It keeps its own 300 Log and 300A
> Summary. [Add another establishment] [Correct these details]

If not its own establishment, the last sentence reads: "Its records
belong to **{parent name}**."

### 2.4 Company details, asked when the forms need them

**When:** first 300A or ITA file, or earlier from Settings. Fields
start empty; establishment type unanswered.

> **Company details for the official forms**
>
> These appear on the 300A Summary and in the ITA submission file.
> Enter them as they should appear; Siteward does not assume them.
>
> Company legal name: [            ]
> Employer Identification Number (EIN, 9 digits, no dashes):
> [         ]
>
> Establishment type:
> ○ Not a government entity
> ○ State government entity
> ○ Local government entity
>
> [Save company details]  [Cancel — nothing is saved]

Refusals, all at once, nothing saved:

> **Company details were not saved.**
>
> - Company legal name is empty.
> - EIN is empty. The ITA file cannot be generated without it.
> - EIN `{value}` is not 9 digits. Enter 9 digits with no dashes.
> - Establishment type is not chosen.
>
> Nothing was saved.

### 2.5 Certifying executive, asked at certification

**When:** manager certifies a 300A (§9.2). Name, title, phone start
empty every year; last year's certifier is never prefilled.

> **Who is certifying this summary?**
>
> A company executive must certify the 300A Summary (29 CFR
> 1904.32(b)(3)–(4)): an owner, an officer, the highest-ranking
> official at the establishment, or that official's supervisor.
>
> Executive's name: [            ]
> Title: [            ]
> Phone: [            ]
> Date of certification: [          ]
>
> [Certify the {year} summary for {establishment}]
> [Cancel — the summary is not certified]

## 3. Today

The header has a **Today** link and eight groups. Open **People**,
**Inspections and actions**, **Incidents**, **Permits and high-risk work**,
**Equipment**, **Site and emergency**, **Reports** or **Settings**.
The current group and page are underlined. Each register with boards
has a line above its heading, for example **Equipment boards**.
Use Tab to reach a group and Enter or Space to open or close it.

### 3.1 Empty day

Setup reminders stay visible above the checks.

> **Today — {date}**
>
> Nothing is waiting today.
>
> ▸ 71 checks with nothing waiting

Opening the last line shows the names of the checks.

### 3.2 A day with work waiting

Overdue work appears first, then work due today, then the other items.
Only checks with results have a card. A check can have items in more
than one group. The following example has four active checks.

> **Overdue corrective actions**
>
> Action | Site | Owner | Due | Source
>
> **Corrective actions due today**
>
> **Heat-plan check missing today**
>
> **Corrective actions due later this week**
>
> **Sites with no emergency card**
>
> ▸ 67 checks with nothing waiting

On a phone the action fields stack under their labels. Follow the
action title to its record.

### 3.3 Hours

Choose **Reports → Hours**. Each row has a **Save** button and a second
button labelled **Delete (cannot be undone; rates lose these hours)**.

## 4. Import: choosing the file, encoding, and delimiter

### 4.1 Import screen

**When:** manager imports a roster, hours, or incident file. Encoding
starts unchosen for every file.

> **Import {roster / hours / incidents}**
>
> File: [Choose file]
>
> **What encoding is this file in?** Nothing is selected yet.
> ○ UTF-8
> ○ Windows-1256 — what Excel on Windows saves for Arabic text as
>   "CSV (Comma delimited)"
>
> Slash dates will be read {day-first (DD/MM/YYYY) / month-first
> (MM/DD/YYYY)}, as chosen in Settings.
>
> [Check the file] — disabled until a file and an encoding are
> chosen. Checking imports nothing; you will see the result before
> anything is added.

### 4.2 File preview: delimiter shown before anything is added

**When:** file checked and readable; shown before applying.

> **Check before importing**
>
> File: `{filename}` — read as {UTF-8 / Windows-1256}.
> Delimiter found: {comma (,) / semicolon (;)}.
> Columns found: {column list}.
> Data rows: {count}. First row read as:
> `{first row, exactly as decoded}`.
>
> If any name or word above is missing or garbled, the encoding
> choice is wrong — go back and choose the other encoding. Nothing
> has been imported yet.
>
> [Import these {count} rows]  [Go back — import nothing]

### 4.3 Wrong encoding: rejected, no character lost

**When:** file does not decode strictly in the chosen encoding (for
example a Windows-1256 Arabic file read as UTF-8).

> **This file was not imported.**
>
> `{filename}` cannot be read as {UTF-8}: it contains bytes that are
> not valid {UTF-8}, first at line {line}. Arabic files saved by
> Excel on Windows are usually Windows-1256.
>
> **0 rows imported. Nothing was added, and no names were deleted
> or replaced.**
>
> [Read it as Windows-1256 instead]  [Choose a different file]

The mirror wording applies when UTF-8 bytes are read as
Windows-1256 and fail the column/name checks: name the chosen
encoding, state 0 imported, offer the other encoding.

### 4.4 Delimiter not recognised

**When:** neither comma nor semicolon produces the expected columns.

> **This file was not imported.**
>
> `{filename}` does not look comma-separated or
> semicolon-separated: the first line reads as one field,
> "`{first line}`". Siteward expects columns separated by commas
> (,) or semicolons (;).
>
> **0 rows imported. Nothing was added.**
>
> Save the file again as CSV with comma or semicolon separators,
> then import it. [Choose a different file]

### 4.5 Missing or wrong columns

> **This file was not imported.**
>
> `{filename}` is missing columns Siteward needs: {missing list}.
> Columns found: {found list}. Expected columns: {expected list}.
>
> **0 rows imported. Nothing was added.** Fix the header row and
> import the file again.

## 5. Import results

### 5.1 Clean import

**When:** every row valid and applied.

Roster:

> **Roster imported from `{filename}`**
>
> Rows read: {read}. Workers added: {added}. Workers updated:
> {updated}. Workers unchanged: {unchanged}. Rows rejected: 0.
> Total workers now: {total} ({site counts}).
>
> Import number: {batch id}. [Undo this import] [View workers]

Hours:

> **Hours imported from `{filename}`**
>
> Rows read: {read}. Rows added: {added}. Rows rejected: 0.
> Hours added: {hours}. Total hours now: {total}
> ({site}: {hours}; {site}: {hours}).
>
> Import number: {batch id}. [Undo this import] [View hours]

Incidents (where incident import exists):

> **Incidents imported from `{filename}`**
>
> Rows read: {read}. Cases added: {added}. Rows rejected: 0.
> Recordability still has to be decided case by case; importing a
> case does not decide it. [Decide the waiting cases]

### 5.2 Errors in the file: all at once, nothing imported yet

**When:** any row invalid. Every error listed with its line number;
valid lines named too.

> **Nothing was imported from `{filename}`.**
>
> Rows read: {read}. Rows with errors: {error rows}. Valid rows:
> lines {valid line list}.
>
> Every error found:
>
> - Line {n}: {error}.
> - Line {n}: {error}.
>
> Fix the file and import it again, or import only the valid rows.
> If you import only the valid rows, lines {skipped line list} will
> be skipped and nothing from them will be added.
>
> [Import only lines {valid line list} — skip lines {skipped line
> list}]  [Import nothing]

Error wordings, one per problem, always with the line number:

- "`full_name` is empty. An empty required field is an error;
  Siteward does not fill it in."
- "`employee_id` is empty." / "`site` is empty." /
  "`hours_worked` is empty." / "`employment_type` is empty. It is
  not filled in as `employee`." / "`day_to_day_supervised` is
  empty. It is not filled in as yes or no."
- "`full_name` contains only spaces, which is empty, not a name."
- "Unknown site `{site}`. Create this establishment first, or fix
  the name to match an existing site exactly."
- "Unknown `employee_id` `{id}`. Import the roster first, or fix
  the id."
- "Duplicate row: same worker, site, and period as line {n}."
- "`employee_id` `{id}` is already used on line {n} with a
  different name or job title."
- "`hire_date` `{value}` is not a calendar date."
- "`hire_date` `{value}` does not fit the chosen day-first format
  (DD/MM/YYYY): month {mm} does not exist. It was not reinterpreted
  as month-first." (Mirror wording for month-first.)
- "`date_of_birth` `{value}` is in the future / after the hire
  date."
- "`sex` value `{value}` is not `M`, `F`, or blank. Blank is
  allowed and stays blank."
- "`employment_type` `{value}` is not `employee` or
  `subcontractor`."
- "`hours_worked` `{value}` is not a number." / "`hours_worked` is
  negative ({value}). Hours cannot be below zero."
- "`period_end` {date} is before `period_start` {date}."
- "Period {start}–{end} overlaps line {n} for {employee_id}.
  Importing both would double-count hours."
- "Outcome is `other_recordable` but `days_away` is {n}: a case
  with days away is classified as days away, the most serious
  outcome."
- "`type_of_incident` `{value}` is not one of the six 300 Log
  types: injury, skin disorder, respiratory condition, poisoning,
  hearing loss, all other illnesses."
- "`days_away` is negative ({value})."

### 5.3 Valid rows only, after explicit confirmation

**When:** manager confirmed §5.2's valid-only import.

> **Part of `{filename}` was imported.**
>
> Rows read: {read}. Rows added: {added} (lines {valid line
> list}). Rows skipped: {skipped} (lines {skipped line list}) —
> nothing from the skipped lines was added.
>
> Import number: {batch id}. [Undo this import] [View the errors
> again]

### 5.4 All rows invalid: zero imported, said plainly

**When:** every data row has an error. No valid-only offer.

> **Nothing was imported from `{filename}`.**
>
> Rows read: {read}. Rows with errors: {read}. **0 rows imported.**
> There is no valid row to import.
>
> Every error found:
>
> - Line {n}: {error}.
>
> Fix the file and import it again. [Choose a different file]

### 5.5 Same file again: already applied, rejected

**When:** file content identical to a file already imported, under
any filename.

> **This file was not imported again.**
>
> `{filename}` is identical to a file already imported on {date}
> at {time} as import {batch id} ({added} rows added then).
> Importing it again would double the numbers, so it was rejected.
>
> **0 rows added. Totals are unchanged:** {total before} before,
> {total after} now.
>
> If this is a corrected file, change its contents and import the
> corrected file; the correction will be shown as its own import.
> [Undo import {batch id}] [Choose a different file]

### 5.6 Same ids, changed content: rejected, stored records unchanged

**When:** roster rows reuse existing `employee_id`s with different
details and the file is not an identical re-import.

> **Nothing was imported from `{filename}`.**
>
> - Line {n}: `employee_id` `{id}` already exists ({stored name});
>   this row says {new name}. A repeat import does not overwrite
>   stored workers silently.
>
> **0 rows added. Stored records are unchanged** — {id} is still
> {stored name}.
>
> To correct a worker, open the worker and correct the record, so
> the correction is visible. [View workers]

An identical re-import of the clean roster that adds nothing reads:

> **Nothing new was imported from `{filename}`.**
>
> Rows read: {read}. Workers added: 0. Workers updated: 0. Workers
> unchanged: {unchanged}. Total workers is still {total}. No
> duplicates were created.

## 6. Inspections, observations, and photos

### 6.1 Start an inspection

> **Start an inspection**
>
> Site: [choose — nothing selected]
> Date: [          ]  Inspector: [            ]
> Area / trade covered: [            ]
>
> [Start inspection]  [Cancel — nothing is saved]

Missing-field refusal (all problems at once, nothing saved):

> **The inspection was not started.** Site is not chosen.
> Inspector is empty. Nothing was saved.

### 6.2 Observation saved; photo kept as the original

> Observation saved at {site}, {area}: "{observation}".
> Photo attached: `{filename}` — the original file is kept with
> this observation. [Add another observation] [Create a corrective
> action from this observation] [Close it now — fixed on the spot]

Without a photo, the second sentence is omitted; no wording claims
a photo exists.

### 6.3 Photo rejected by content, not by name

**When:** uploaded file is not an image, whatever its extension.

> **That file is not a photo, so it was not attached.**
>
> `{filename}` is not a JPEG or PNG image — Siteward checked the
> file's contents, not its name. It was not stored.
>
> The observation has not been saved yet. Choose a real photo, or
> save the observation without a photo.
>
> [Choose a different photo] [Save observation without a photo]
> [Cancel — nothing is saved]

### 6.4 Finish the round: open observations listed

> **Inspection finished — {site}, {date}, {inspector}**
>
> Observations recorded: {count}. Still open: {open count}.
>
> - "{observation}" ({area}) — no owner yet.
>   [Create a corrective action] [Close — fixed on the spot]
>
> Nothing found on this walk is left without an owner or a closure
> once every open observation above has one of the two.

### 6.5 Closed on the spot

**When:** observation closed during the round. Note required.

> **Close this observation now**
>
> What was done: [            ]
>
> [Close observation]  [Cancel — it stays open]

Empty note:

> The observation was not closed: "what was done" is empty. Say
> what was done, or leave the observation open. It is still open.

Saved:

> Observation closed on the spot: "{observation}". Done:
> {note}. [Reopen this observation]

## 7. An injury or illness: the decision, with why

### 7.1 Facts first, entered once

> **Record an injury or illness**
>
> Who: [choose worker]  Site: [choose — nothing selected]
> Date: [          ]  Time of event: [      ]
> ○ Time cannot be determined
> Where it happened: [            ]
> What the worker was doing just before: [            ]
> What happened: [            ]
> Injury or illness, and body part: [            ]
> Object or substance that directly harmed the worker:
> [            ]
> Treatment given: [            ]
> Treating physician: [            ]
> Treatment facility (if treatment was away from the worksite):
> [            ]
> Treated in an emergency room? ○ Yes ○ No
> Hospitalized overnight as an in-patient? ○ Yes ○ No
>
> [Save the facts and answer the decision questions]
> [Cancel — nothing is saved]

Unknown time is stored and shown as "time cannot be determined",
never as midnight or 00:00. Unanswered yes/no questions block the
decision with §7.6; they are never assumed to be "no".

### 7.2 The decision questions, in order, rule shown

**When:** after facts are saved. One question at a time; each shows
its section. Nothing is pre-answered.

> **Question 1 of 4 — Is this a new case? (1904.6)**
>
> ○ Yes — a new event or exposure caused this injury or illness.
> ○ No — the same injury or illness as case {case number}, with no
>   new event or exposure, and the worker had not fully recovered.
>
> [Continue]

> **Question 2 of 4 — Is it work-related? (1904.5)**
>
> Did an event or exposure in the work environment cause or
> contribute to this, or significantly aggravate a pre-existing
> condition?
>
> ○ Yes.
> ○ No — one of these exceptions applies:
>   ○ Symptoms merely surfaced at work; the cause was outside work.
>   ○ Voluntary participation in a wellness or fitness activity.
>   ○ Eating, drinking, or preparing food for personal consumption.
>   ○ Personal task outside assigned working hours.
>   ○ Personal grooming, self-medication for a non-work condition,
>     or intentionally self-inflicted injury.
>   ○ Motor-vehicle accident in the company parking lot or access
>     road while commuting.
>   ○ Common cold or flu.
>   ○ Mental illness, with no licensed professional's opinion that
>     work caused or aggravated it.

> **Question 3 of 4 — Does it meet a general recording criterion?
> (1904.7)**
>
> Tick every outcome that applies. Tick none if none applies.
>
> ☐ Death
> ☐ Days away from work: [   ] days
> ☐ Restricted work or transfer to another job: [   ] days
> ☐ Medical treatment beyond first aid
> ☐ Loss of consciousness
> ☐ Significant injury or illness diagnosed by a physician or other
>   licensed health care professional: [diagnosis]
>
> First aid only is **not** medical treatment beyond first aid. The
> complete first-aid list (1904.7(b)(5)(ii)) is: non-prescription
> medication at non-prescription strength; tetanus immunizations;
> cleaning, flushing, or soaking wounds on the skin surface; wound
> coverings, butterfly bandages, and Steri-Strips; hot or cold
> therapy; non-rigid support such as elastic bandages; temporary
> immobilization during transport; drilling a fingernail or toenail
> or draining a blister; eye patches; removing foreign bodies from
> the eye by irrigation or a cotton swab; removing splinters or
> foreign material by irrigation, tweezers, cotton swabs, or other
> simple means; finger guards; massages; drinking fluids for relief
> of heat stress. Anything not on this list — sutures, for
> example — is medical treatment beyond first aid.

> **Question 4 of 4 — Does a special criterion apply?
> (1904.8–1904.11)**
>
> ☐ Needlestick or cut from a sharp object contaminated with
>   another person's blood or other potentially infectious
>   material (1904.8)
> ☐ Medical removal under an OSHA standard (1904.9)
> ☐ Occupational hearing loss: standard threshold shift and total
>   hearing level 25 dB or more above audiometric zero, same ear
>   (1904.10) — total hearing level: [   ] dB
> ☐ Tuberculosis infection after exposure to a known active case
>   (1904.11)
> ☐ None of these

### 7.3 Recordable: decision, why, section, next duty

> **Recordable — {employee}, {site}, {incident date}**
>
> Why: {plain-words reason, e.g. "work-related new case with 5
> days away from work and 3 restricted days after"} —
> {section, e.g. 1904.7(b)(3) and (b)(4)}.
>
> Classification: {death / days away / job transfer or restriction
> / other recordable} (the most serious outcome; a case is
> classified once). Days away (K): {k}. Days restricted or
> transferred (L): {l}. Type: {injury / skin disorder /
> respiratory condition / poisoning / hearing loss / all other
> illnesses}. Log case number: {case number} ({establishment}).
>
> Enter this case on the {establishment} 300 Log within 7 calendar
> days — by {deadline} (1904.29(b)(3)).
>
> [View the log entry] [Create a corrective action]
> [Correct the facts or answers]

Day-count note shown when a count reaches the cap:

> Day counts stop at 180 (1904.7(b)(3)(vii)). This case shows
> {k} days away and {l} restricted days, capped at 180 in total.

### 7.4 Not recordable: decision, why, section, kept on file

> **Not recordable — {employee}, {site}, {incident date}**
>
> Why: {plain-words reason} — {section}.
>
> This case is not entered on the 300 Log and is counted in no
> rate and no form total. The facts and this decision are kept, so
> the company can show later why it is not on the log. If the facts
> change — treatment escalates, days away are prescribed — reopen
> the case and the questions are walked again.
>
> [Reopen this case] [Back to cases]

Reason wordings:

- "treatment was first aid only ({treatment}, on the first-aid
  list), and no other recording criterion is met" —
  1904.7(b)(5)(ii).
- "not work-related: {exception in plain words}" — 1904.5(b)(2).
- "not a new case: the same injury or illness as case {case
  number}, with no new event or exposure. Update that case instead
  of recording a second one" — 1904.6.
- "work-related and a new case, but no general or special recording
  criterion is met" — 1904.7, 1904.8–1904.11.

### 7.5 Severe-event reporting flag (1904.39)

**When:** facts match, immediately, whatever the recordability
decision. Shown as a banner on the case; the program never files
the report.

> **Report this to OSHA — deadline {date and time}**
>
> A work-related {fatality must be reported within 8 hours /
> in-patient hospitalization, amputation, or loss of an eye must be
> reported within 24 hours} of finding out (1904.39). This applies
> to every employer. Report by phone to the nearest OSHA Area
> Office, the 24-hour hotline 1-800-321-6742, or the online form
> at osha.gov. Siteward does not file this report for you.
>
> [Record that it was reported: when, how, by whom]

After recording:

> Severe-event report recorded: reported {date and time} by
> {name}, by {phone to Area Office / hotline / online form}.
> [Correct this record]

Emergency-room treatment alone, with no in-patient hospitalization,
shows no flag and no wording suggesting one.

### 7.6 Decision cannot be made yet

**When:** a question is unanswered or a deciding fact is missing.

> **No decision yet — {employee}, {site}, {incident date}**
>
> The recordability decision needs: {missing answers or facts}.
> Siteward does not assume an answer. The case stays in “Cases
> needing attention” on Today. It counts toward rates and form
> totals only after a decision.
>
> [Answer the remaining questions]

### 7.7 Privacy-concern case

**When:** case type is a privacy-concern case (1904.29(b)(6)–(9)).

> This is a privacy-concern case. The 300 Log will show "Privacy
> Case" instead of the worker's name, and a separate confidential
> list keeps the case number with the name (1904.29(b)(7)–(9)).
> The description will not identify the worker.

## 8. Corrective actions

### 8.1 Create and assign

> **Create a corrective action**
>
> What must be done: [            ]
> Site: [choose — nothing selected]
> Owner (a named person): [            ]
> Due date: [          ]
> Answers: {observation / case {case number} / standalone}
>
> [Assign this action]  [Cancel — nothing is saved]

Assigned:

> Action assigned: "{action}" — {site}, owner {owner}, due
> {due date}. It will appear in the overdue list if it is still
> open after {due date}. [Correct owner or due date]

Refusal, all problems at once, nothing saved:

> **The action was not created.** Owner is empty — an action needs
> a named owner. Due date is empty. Nothing was saved.

### 8.2 Overdue line

> **Overdue:** "{action}" — {site}, owner {owner}, due {due date}
> ({days} days overdue). From: {source}. [Close with evidence]
> [Correct owner or due date]

### 8.3 Close: evidence required

> **Close this action**
>
> "{action}" — {site}, owner {owner}, due {due date}.
>
> Evidence (photo or document showing the fix): [Choose file]
> Closing note: [            ]
> Verified by: [            ]
>
> [Close this action]  [Cancel — it stays open]

Evidence-free closure refused:

> **This action was not closed.**
>
> Closing needs evidence — a photo or document showing the fix —
> plus a closing note and who verified it. {Missing items list.}
>
> The action is still open{ and still overdue}. Add the evidence
> and close it again.

A non-image evidence file is refused with §6.3's wording, naming
the action: "It was not stored, and the action is still open."

Closed:

> Action closed: "{action}" — {site}. Evidence:
> `{evidence filename}`. Note: {note}. Verified by {verifier} on
> {date}. [Reopen this action]

### 8.4 Reopen a rejected fix

> **Reopen this action**
>
> "{action}" was closed on {date} by {verifier}. Why is it being
> reopened? [            ]
>
> [Reopen it]  [Cancel — it stays closed]

Empty reason:

> The action was not reopened: the reason is empty. Say why the
> fix was rejected, or leave the action closed. It is still
> closed.

Reopened:

> Action reopened: "{action}" — {site}, owner {owner}, due
> {due date}. Reason: {reason}. The history keeps the assignment,
> the closure, and this reopening. {It is back in the overdue list
> because its due date has passed.}

## 9. Month-end rates and report

### 9.1 Choose site and period

> **Month-end report**
>
> Site: ○ {each establishment} ○ All sites
> Period: [month] [year]
>
> Rates are computed from hours and cases already entered. Nothing
> is typed in here.

### 9.2 Report with inputs and labelled numerator

Hours have at most two decimal places. The rate uses the full allocation.
Quarterly and annual reconciliation tables show a **Cause** for each
change. For example, a combined line might show “Alpha: hours entry #1
(W1, 2026-01-01 to 2026-01-31): 100 -> 110 hours allocated in 2026-01”.
That entry also appears on the Alpha line. A transferred case appears
as “left” on its former site and “entered” on its new site.

> **{Site / All sites} — {period}**
>
> Total hours worked: {hours}.
> Recordable cases: {cases} (deaths G={g}, days-away H={h},
> restriction/transfer I={i}, other recordable J={j}).
>
> **TRIR {rate}** — ({trir cases} cases × 200,000) ÷ {hours}
> hours. TRIR numerator: {H + I + J recordable cases; deaths
> shown separately above and not in the rate / G + H + I + J, all
> recordable cases including deaths}, as chosen in Settings.
>
> **DART {rate}** — ({dart cases} cases × 200,000) ÷ {hours}
> hours. DART numerator: H + I cases (days away, restricted, or
> transferred).
>
> Open actions: {open}. Overdue actions: {overdue}. Inspections
> done: {inspections}. Observations by area: {area counts}.
>
> [Print or export this report]

Zero cases with hours present:

> **TRIR 0.00** and **DART 0.00** — 0 recordable cases in {hours}
> hours worked. The rates are zero because there were no cases,
> not because hours are missing.

### 9.3 Missing hours: rate refused, never guessed

**When:** no hours, or hours missing for part of the scope.

> **No rate for {site} in {period}.**
>
> There are no hours recorded for {site} in {period}, so there is
> no denominator. Siteward does not print a rate over zero hours
> or guessed hours.
>
> Cases in the period: {cases}. Import the hours for {period},
> then run the report again. [Import hours]

Partial scope:

> **No combined rate for {period}.**
>
> Hours are missing for {site} in {period} ({other site} has
> {hours} hours). A combined rate would mix cases from both sites
> with hours from one. Import the missing hours, or run the report
> for {other site} alone.

## 10. Year-end: 300 Log, 300A, 301, ITA file

### 10.1 300 Log review and correction

> **OSHA 300 Log — {establishment}, {year}**
>
> {count} recordable cases. Review every line before finalising:
> case number, name, job title, date, where it happened,
> description, classification, day counts, and type. Corrections
> are kept in the record's history.
>
> Page totals: G={g}, H={h}, I={i}, J={j}, K={k}, L={l};
> injuries (M1)={m1}, skin (M2)={m2}, respiratory (M3)={m3},
> poisonings (M4)={m4}, hearing loss (M5)={m5}, other illnesses
> (M6)={m6}.
>
> [Correct a line] [Print the log]

No recordable cases:

> **OSHA 300 Log — {establishment}, {year}**
>
> No recordable cases in {year}. The log has no lines; the 300A
> Summary is still produced and posted (1904.32(b)(2)).

### 10.2 300A Summary, certification, posting

> **OSHA 300A Summary — {establishment}, {year}**
>
> Deaths (G): {g}. Days-away cases (H): {h}. Transfer/restriction
> cases (I): {i}. Other recordable (J): {j}.
> Total days away (K): {k}. Total days restricted/transferred
> (L): {l}.
> Injuries (M1): {m1}. Skin disorders (M2): {m2}. Respiratory
> conditions (M3): {m3}. Poisonings (M4): {m4}. Hearing loss
> (M5): {m5}. Other illnesses (M6): {m6}.
> Establishment: {name}, {street}, {city}, {state} {zip}.
> Company: {company legal name}. Industry: {industry}. NAICS:
> {naics}.
> Annual average number of employees: {average}. Total hours
> worked: {hours}.
>
> Employees and their representatives may see these records
> (1904.35). Knowingly falsifying this document may result in a
> fine.
>
> [Certify this summary] [Correct a figure]

Certified:

> Summary certified for {establishment}, {year}, by {executive},
> {title}, on {date}. Post the Summary — only the Summary, not the
> Log — where employees can see it, from 1 February to 30 April
> {following year} (1904.32(b)(5)–(6)). [Correct the certification]

Uncertified reminder on the year-end screen:

> The {year} summary for {establishment} is not certified yet. A
> company executive must certify it before it is posted
> (1904.32(b)(3)–(4)).

### 10.3 301 per case; retention and access

> **OSHA 301 Incident Report — case {case number},
> {establishment}**
>
> {employee}, {job title}. Incident {date} at {time / time cannot
> be determined}. Physician: {physician}. Facility: {facility}.
> Emergency room: {yes/no}. Hospitalized overnight: {yes/no}.
>
> [Print this report] [Correct the case]

Year-end retention wording, shown with the forms:

> Keep the 300 Log, the privacy-case list if there is one, the
> 300A Summary, and the 301 reports for 5 years following {year}
> (1904.33). Update the 300 Log if case facts change during that
> time. Employees and their representatives may see the records
> (1904.35); government representatives must be given access
> within 4 business hours (1904.40).

### 10.4 ITA coverage: rule and inputs shown, manager confirms

**When:** before any ITA file is generated. Nothing is pre-ticked.

> **Must {establishment} submit injury data to OSHA's ITA for
> {year}?**
>
> The rule (1904.41): establishments with 20–249 employees in an
> Appendix A industry — construction (NAICS 23) is one — submit
> 300A summary data. Establishments with 250 or more employees
> submit 300A summary data. Establishments with 100 or more
> employees in an Appendix B industry — for construction, only
> NAICS 2381 — also submit 300/301 case data. Submission, with the
> establishment EIN, is due 2 March {following year}.
>
> Inputs for {establishment}: annual average employees
> {average}; NAICS {naics} ({industry}); EIN {ein / not entered
> yet}.
>
> On these inputs: {300A summary data is required / this
> establishment is below 20 employees, so submission is not
> routinely required / 300A summary data and 300/301 case data are
> required}.
>
> Siteward does not decide coverage for you. Confirm the inputs
> are right:
>
> ☐ The employee count and NAICS above are correct for
>   {establishment} in {year}.
>
> [Generate the ITA file] — disabled until the box is ticked.
> [Correct the inputs]

EIN missing:

> The ITA file was not generated: no EIN is entered for the
> company. Enter the 9-digit EIN (no dashes) in Company details,
> then generate the file. Nothing was generated.

### 10.5 ITA file generated

> **ITA file generated: `{filename}`**
>
> {count} establishment row(s) for {year}, in OSHA's ITA CSV
> format (300A summary). Upload it at osha.gov/injuryreporting by
> 2 March {following year}. Siteward does not submit it for you.
>
> {Establishment rows labelled "not routinely required" are
> included for checking only, as you confirmed.}
>
> [Download the file] [Generate again — replaces this file]

Case-detail file, where required or generated for checking:

> **ITA case file generated: `{filename}`**
>
> {count} recordable case row(s) for {year}. The file contains no
> employee names, physician names, facility names, addresses, or
> phone numbers. Dates in this file are month/day/year, as the ITA
> format requires — not the import date format.

## 11. Undo and correct: everything from the screen

General confirmation pattern. Every undo/correct confirmation names
the record, what will change, what will **not** change, and that the
history keeps both versions. Cancelling always reads:

> [Cancel — nothing changes]

and the result always reads what actually happened, for example:

> Corrected: {record}. {Field} was {old value}; it is now {new
> value}. The earlier value stays in the record's history.

### 11.1 Change a setting

> **Change {setting}?**
>
> It is now: {current choice}. Changing it to {new choice} will
> {consequence: "read slash dates in future imports month-first;
> dates already imported keep the meaning they were read with" /
> "label future rate reports with the G + H + I + J numerator;
> reports already printed keep their label" / "change the rules
> shown for new cases; cases already decided keep their decision
> and section until reopened"}.
>
> [Change it]  [Cancel — nothing changes]

### 11.2 Correct an establishment or company detail

> **Correct {establishment} details**
>
> Changing {field} from {old value} to {new value} changes it on
> the 300 Log header, the 300A Summary, and future ITA files for
> this establishment. Cases, hours, and actions already recorded
> do not move to another establishment.
>
> [Save the correction]  [Cancel — nothing changes]

Moving records between establishments is its own named action,
never a side effect of renaming:

> **Move {count} record(s) from {site} to {other site}?**
>
> This changes both establishments' logs, summaries, and rates
> for {periods}. The move is recorded in each record's history.
>
> [Move them]  [Cancel — nothing changes]

### 11.3 Undo an import

> **Undo import {batch id}?**
>
> This removes the {added} {workers / hours rows / cases} added
> from `{filename}` on {date}. Totals go from {total now} back to
> {total before}. Records that existed before the import are not
> touched. The import stays listed as undone, with its counts.
>
> [Undo this import]  [Cancel — nothing changes]

Undone:

> Import {batch id} undone: {removed} rows removed. Totals are
> back to {total}. [Import a corrected file]

Blocked because later records depend on the import:

> **Import {batch id} cannot be undone yet.**
>
> {count} later record(s) use what it added: {list — cases,
> actions, hours}. Undoing now would orphan them. Correct those
> records first, or correct the imported rows one by one.
> Nothing was removed.

### 11.4 Correct a worker or an hours row

> **Correct {employee_id} — {name}**
>
> {Field}: was {old value}, will become {new value}. {Consequence,
> e.g. "The name on the 300 Log and 301 for case {case number}
> changes to match." / "Hours for {period} change from {old} to
> {new}; rates for {period} will be recomputed from the corrected
> hours."}
>
> [Save the correction]  [Cancel — nothing changes]

### 11.5 Correct an inspection, observation, or photo

> **Correct this observation**
>
> "{observation}" — {site}, {area}, {date}. Editing the text,
> area, or severity keeps the original in the history. Replacing
> the photo keeps the original file listed as replaced, with the
> date. Actions already created from this observation do not
> change.
>
> [Save the correction]  [Replace the photo]
> [Withdraw this observation]  [Cancel — nothing changes]

Withdraw confirmation:

> **Withdraw this observation?**
>
> It leaves the open list and the inspection's counts. It is not
> deleted: it stays in the inspection record as withdrawn, with
> your reason: [            ]
>
> [Withdraw it]  [Cancel — nothing changes]

### 11.6 Reopen or correct a case

> **Reopen case {case number} — {employee}, {incident date}**
>
> Current decision: {recordable / not recordable} — {why} —
> {section}. Reopening walks the decision questions again with
> the corrected facts. If the decision changes, the 300 Log line,
> the 300A totals, the rates, and any ITA file already generated
> for {year} no longer match; Siteward will list what to
> regenerate. The earlier decision stays in the case history.
>
> What changed? [            ]
>
> [Reopen and re-decide]  [Cancel — nothing changes]

Decision changed after reopening:

> Decision changed for {employee}: was {old decision} ({old why} —
> {old section}); now {new decision} ({new why} — {new section}).
> {Log consequence: "Case {case number} was added to the
> {establishment} 300 Log." / "Case {case number} was removed from
> the 300 Log; the removal is recorded in the case history."}
> Regenerate: {300A Summary / ITA file / month-end report for
> {period}}.

Day-count or classification correction:

> **Correct case {case number}**
>
> {Field}: was {old value}, will become {new value}. The 300 Log
> line, page totals, 300A totals, and {period} rates change to
> match. The earlier value stays in the case history.
>
> [Save the correction]  [Cancel — nothing changes]

### 11.7 Correct, reassign, or reopen an action

Owner/due-date correction:

> **Correct this action**
>
> "{action}" — owner was {old owner}, will become {new owner};
> due date was {old date}, will become {new date}. {Overdue
> consequence: "It leaves the overdue list." / "It enters the
> overdue list, because the new due date has passed."} The
> earlier assignment stays in the history.
>
> [Save the correction]  [Cancel — nothing changes]

Reopening a closed action uses §8.4. Withdrawing an action created
in error:

> **Withdraw this action?**
>
> "{action}" leaves the open and overdue lists. It is not deleted:
> it stays in the record as withdrawn, with your reason:
> [            ]
>
> [Withdraw it]  [Cancel — nothing changes]

### 11.8 Correct a certification or a generated file

> **Correct the {year} certification for {establishment}?**
>
> It was certified by {executive}, {title}, on {date}. Correcting
> it records a new certifier and date; the earlier certification
> stays in the history. If the summary was already posted, post
> the corrected summary in its place.
>
> [Correct the certification]  [Cancel — nothing changes]

> **Generate the ITA file again?**
>
> The new file replaces `{filename}` generated on {date}. If the
> earlier file was already uploaded to OSHA, generating a new one
> here does not change what OSHA received; upload the corrected
> file there as well.
>
> [Generate the replacement file]  [Cancel — nothing changes]

## 12. Refused submissions: foreign origin, host, or token

These messages state that nothing was saved and never reveal token
values. They are the same whatever form was submitted.

### 12.1 Foreign Origin

**When:** a POST arrives with an Origin that is not this Siteward
screen (another site open in the browser trying to submit a form
here).

> **That submission was refused. Nothing was saved.**
>
> It did not come from this Siteward screen, so Siteward did not
> act on it. If you were filling in a form here, open Siteward
> again and submit it from this screen.

### 12.2 Foreign Host

**When:** a POST arrives addressed to a host name Siteward does not
serve.

> **That submission was refused. Nothing was saved.**
>
> It was addressed to a different site name than this Siteward
> screen. Open Siteward at its usual address and submit the form
> from there.

### 12.3 Missing or wrong form token

**When:** a POST arrives without the form's token, or with a token
that does not match (including a form left open too long).

> **That submission was refused. Nothing was saved.**
>
> The form's security token was missing or did not match, so
> Siteward cannot tell the submission came from this screen.
> Reload the page and submit the form again; what you typed may
> need to be entered again.

## 13. Ordinary form refusals

**When:** a screen form is submitted with an empty required field or
an invalid value. All problems at once; nothing saved; the form
keeps what was typed.

> **Nothing was saved.**
>
> - {Field} is empty. Siteward does not fill it in.
> - {Field} `{value}` is not a calendar date.
> - {Field} must be answered: choose Yes or No. It is not assumed
>   to be No.
> - {Field} `{value}` is already used by {record}. Open that
>   record to correct it instead of creating a second one.
>
> Fix the fields above and save again.

Saved confirmation for an ordinary record (only when it saved):

> Saved: {record summary}. [Correct it] [Back to {list}]
