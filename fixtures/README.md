# Siteward fixtures

Ordinary files of the kind a spreadsheet or HR export produces, for walking
the safety manager's day (see `docs/user-day.md`) and for checking the
program's arithmetic against the totals below.

## Before importing anything

Run this walkthrough against its own database, separate from any
real records: `SITEWARD_DB=example.db python3 -m siteward`. The
sites, settings and totals below are the example's own; importing
them into a database that already holds real sites and hours mixes
the example figures into the real rates and the totals below stop
matching.

1. Create two sites (establishments) with exactly these names:
   `Riverside Tower` and `North Depot`.
2. Choose the import date format **day-first** (`DD/MM/YYYY`) when the
   program asks. There is no default: slash dates are only read under the
   format the user chose.
3. Import `clean/roster.csv` first, then `clean/hours.csv`.

### Date formats in these files

Two formats appear, on purpose:

- ISO `YYYY-MM-DD` (e.g. `2024-02-01`) — unambiguous, always accepted.
- Slash `DD/MM/YYYY` (e.g. `05/01/2024`) — read **only** under the
  day-first setting chosen above, so `05/01/2024` is 5 January 2024
  (roster line 3, Omar Hassan). Under a month-first setting the same text
  would be 1 May; the program must never guess which. A slash date that
  cannot fit the chosen format (e.g. `01/13/2024` under day-first, dirty
  roster line 7) is an import error naming the line, not a cue to
  reinterpret it the other way.

## clean/ — a set that imports without errors

### clean/roster.csv (40 workers)

- 24 workers at Riverside Tower (`E001`–`E024`), 16 at North Depot
  (`E025`–`E040`). Everyone was hired before 2026 and stays all year, so
  the annual average number of employees is 24 and 16 (see
  the totals below).
- Arabic and English names side by side (e.g. Ahmed El-Sherif, Sara Nasser,
  James Miller). Names and job titles containing commas are quoted, as a
  spreadsheet would write them: `"Hassan, Nour El-Din"` (line 20),
  `"Foreman, steel"` (line 5).
- Hire dates mix ISO and day-first slash dates (see above).
- `E024` and `E037` are subcontractors with `day_to_day_supervised=yes`;
  their cases and hours belong on this company's records under
  1904.31(a) (see `docs/sources.md`).

### clean/hours.csv (480 rows)

One row per worker per month for 2026 (40 × 12). Everyone works 160 hours
in a month except four variations:
`E003` February 152, `E010` June 176, `E025` March 144, `E030`
September 168. Annual totals: Riverside Tower 46,088 hours, North Depot
30,712 hours, combined 76,800 hours.

### clean/incidents.csv (6 cases, with the expected decision)

| incident | date | site | expected | why (section) |
| --- | --- | --- | --- | --- |
| INC-2026-001 | 2026-01-14 | Riverside Tower | not recordable | first aid only — wound cleaned and bandaged (1904.7(b)(5)(ii)) |
| INC-2026-002 | 2026-02-03 | Riverside Tower | recordable, days away | 5 days away then 3 restricted (1904.7(b)(3), (b)(4)) |
| INC-2026-003 | 2026-02-18 | Riverside Tower | recordable, other | sutures = medical treatment beyond first aid (1904.7(b)(5)(ii)(D)) |
| INC-2026-004 | 2026-03-09 | North Depot | recordable, job transfer/restriction | 4 restricted days (1904.7(b)(4)) |
| INC-2026-005 | 2026-03-22 | North Depot | not recordable | not work-related — motor vehicle accident in company parking lot while commuting (1904.5(b)(2)(vii)) |
| INC-2026-006 | 2026-11-06 | Riverside Tower | recordable, other, hearing loss | standard threshold shift and total hearing level 30 dB (1904.10(a)) |

The file carries the full facts for each case (activity before, what
happened, treatment, physician, facility, emergency room / inpatient,
day counts, type) plus `expected_recordable`, `expected_reason`, and
`source_section` columns so the expected decision can be checked
and its stated reason. Recordable cases carry their per-establishment
log case number; not-recordable cases have none.

### clean/inspection-photo.jpg

A 640×480 JPEG of a slab edge with guardrail, standing in for a phone
photo attached to an inspection observation.

## dirty/ — every error, by line number

Import behaviour expected for every dirty file: **all** errors reported
at once with line numbers, nothing imported from a file with errors
(unless the user explicitly confirms importing only the valid rows after
seeing which lines are skipped), and never a "success" message when zero
rows went in.

### dirty/roster.csv

Assumes the two sites exist and the roster is empty. Valid rows: lines 2
and 11 (line 11 proves quoted commas and a day-first slash date are not
errors). Errors:

| line | error |
| --- | --- |
| 3 | exact duplicate of line 2; `employee_id` E101 already used |
| 4 | `full_name` is missing |
| 5 | unknown site `South Yard` |
| 6 | `hire_date` 31/02/2024 is not a calendar date |
| 7 | `hire_date` 01/13/2024 does not fit the chosen day-first format (month 13); must not be reinterpreted as month-first |
| 8 | `sex` value `X` is not `M`, `F`, or blank |
| 9 | `employee_id` is missing |
| 10 | `employee_id` E101 already used on line 2 with a different name and job title |
| 12 | `employment_type` `volunteer` is not `employee` or `subcontractor` |
| 13 | `date_of_birth` 2030-01-01 is in the future and after the hire date |
| 14 | `site` is missing |

### dirty/hours.csv

Assumes the clean roster is imported and the two sites exist. Valid
rows: lines 2, 11, and 13 (line 13 proves day-first slash period dates
are accepted under the day-first setting; the 160.5 on line 12 is a
valid decimal — that row's error is the overlap, not the decimal).
Errors:

| line | error |
| --- | --- |
| 3 | exact duplicate of line 2 (same worker, site, and period) |
| 4 | unknown `employee_id` E999 |
| 5 | unknown site `South Yard` |
| 6 | `hours_worked` is missing |
| 7 | `hours_worked` is negative (-8) |
| 8 | `hours_worked` is not a number (`forty`) |
| 9 | `period_end` is before `period_start` |
| 10 | `period_end` 2026-02-31 is not a calendar date |
| 12 | period overlaps line 11 for the same worker (E008: 2026-01-01–2026-01-31 overlaps 2026-01-15–2026-02-14); importing both would double-count hours |

### dirty/incidents.csv

Assumes the clean roster is imported and the two sites exist. Every data
row has an error:

| line | error |
| --- | --- |
| 2 | unknown `employee_id` E999 |
| 3 | outcome `other_recordable` but `days_away` is 4 — a case with days away is classified as days away, the most serious outcome |
| 4 | `incident_date` 2026-13-01 is not a calendar date; `days_away` is negative (-2) |
| 5 | unknown site `South Yard`; `type_of_incident` `broken_bone` is not one of the six 300-log types (injury, skin disorder, respiratory condition, poisoning, hearing loss, all other illnesses) |
| 6 | `employee_id` is missing |

### dirty/not-a-photo.jpg

A text file renamed to `.jpg`. An inspection-photo upload must reject it
as not an image, by content, not by extension.
