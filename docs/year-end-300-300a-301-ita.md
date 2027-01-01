# Siteward — Year-end: 300, 300A, 301, ITA

## Year-end: 300, 300A, 301, ITA

This page explains the year-end OSHA forms and electronic submission
Siteward prepares from the cases recorded during the year.

- **Form 300 Log** and **Form 301 Incident Report** per recordable
  case, entered within 7 calendar days (1904.29); equivalent forms with
  the same information are allowed, and computer records are allowed if
  equivalent forms can be produced. Forms:
  <https://www.osha.gov/recordkeeping/forms>
  Correcting a worker's name spelling on the worker screen carries
  onto that worker's current cases, so the current log and Form 301
  name them correctly; an already-issued report copy stays frozen
  with the name it was issued under.
- **Form 300A Summary**: column totals (zeros if no cases), annual
  average employees and total hours entered by you (worksheet in the
  forms package: pay-period average rounded up; actual hours rounded
  up), certified by a company executive, posted February 1 to April 30
  of the following year, with the employee-access and falsification
  statements on its face (1904.32,
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.32>).
  Saving a certification freezes the figures certified (every column
  total, the average, and the hours); if a later case correction moves
  any of them, the face warns **changed since certification — stale
  until re-certified**, lists each figure old → new beside the
  as-certified figures, and no longer presents the current figures as
  certified. Re-certifying on the same screen freezes the new
  figures; clearing the certification is also on that screen, and
  every save is in Corrections old → new. A certification recorded
  before frozen figures existed warns the same way until re-certified,
  because its certified figures cannot be shown. A year/forms/ITA URL
  naming a site that does not exist is refused by name (404) and
  produces and saves nothing, never another establishment's records;
  the average and hours must be whole numbers above zero (hours ÷
  average under the ITA 8760 check) and a certification needs
  certifier, title, phone, and a real date together — every error is
  named at once and nothing is saved. A control character in the
  certifier, title, phone, or `change_reason` is refused by name
  with its U+ code instead of being frozen into the posted summary
  or the ITA file; a tab and clean Arabic text record whole. A
  typed `form` value on the 300A screen that is not the clear form
  is refused by name and certifies and clears nothing, never
  silently treated as the certification form. A summary for a year
  the establishment did not operate — opened after that year ended
  or closed before it began — is refused naming the year and the
  opened or closed date, draft and certification alike, so a
  wrong-year entry freezes no figures for a ghost year.
  The **Year board** (`/year-board?year=YYYY`) reads the same
  summaries per site for the year you enter — certified with
  certifier and date, draft, or missing, the certified share
  of the sites that owe a separate summary (undefined when
  none does), and other years counted apart; a short-term
  site whose records are kept on another establishment's log,
  a site opened after the year, and a site closed before it
  owe no separate summary for that year and count apart,
  never as missing;
  no year is assumed, and the board CSV (`/year-board.csv`)
  writes one row per site with the year in every row and
  formula-leading cells escaped. The **Certifier board**
  (`/certifier-board?asof=YYYY-MM-DD`) reads the same summaries
  per certifier as recorded — live certifications by the date
  you enter, each certifier's share of them (undefined when
  none live), sites, years, and titles, and the latest live
  certification; certifications after the date and summaries
  with no certifier count apart, no date is assumed, and the
  board CSV (`/certifier-board.csv`) writes one row per
  certifier with the as-of date in every row and
  formula-leading cells escaped. A certifier typed with
  different case or spacing is the same certifier and counts
  once, under the spelling first recorded.
- **ITA CSV files**: the 300A summary CSV and the 300/301 case-detail
  CSV follow OSHA's ITA CSV Upload Requirements (last update
  December 2026),
  <https://www.osha.gov/sites/default/files/osha_ita_csv_specifications.pdf>
  — column order, EIN 9 digits without dashes, size and establishment
  type codes, whole numbers only, `no_injuries_illnesses` 1/2, case
  outcome and type codes, `mm/dd/yyyy` dates, and no personally
  identifiable information in the case file. The case file's
  `incident_description` carries the injury/illness, the body parts
  affected, and the object/substance that directly injured or made the
  person ill, as the specification requires in that one field (255
  characters; over that, no file is produced and the case is named —
  nothing is truncated for you). If anything required is
  missing, no file is produced and every problem is listed at once.
  The 300A file's `change_reason` column (optional, 100 characters,
  the reason the summary was resubmitted) is entered by you on the
  300A screen and carried into both the single-establishment and
  all-establishments 300A CSVs; blank means a first submission, it is
  never invented, and over 100 characters saving is refused rather
  than truncated. A certified summary that has gone stale (a late
  case moved a certified figure, or no certified figures were
  recorded) produces no ITA 300A file, single-establishment or
  all-establishments: the refusal names each figure old → new, and
  re-certifying on the 300A screen clears it (same specification,
  <https://www.osha.gov/sites/default/files/osha_ita_csv_specifications.pdf>).
  The header rows match OSHA's official template files, retrieved
  2026-12-29: 300A template
  <https://www.osha.gov/injuryreporting/osha_ita_summary_data_csv_template-revised.csv>
  (its column 2 is `ein`, where the specification PDF says
  `ein_number` — the template spelling is what the file writes) and
  300/301 template
  <https://www.osha.gov/sites/default/files/ita_template_form_300-301_csv_data.csv>.
- **Checking a received ITA file**: Year-end forms → "Check a
  received ITA file" reads back a 300A summary or 300/301 case CSV
  from another system, a prior year, or a returned file, without
  importing anything. You choose the file kind and the encoding
  (UTF-8 or Windows-1256; nothing is preselected or guessed), the
  delimiter read is named, and the result shows the file's SHA-256,
  rows, columns, accepted rows, every error at once with row and
  column, warnings separate from errors, and a non-empty/empty count
  for every column. Any error means 0 accepted. The header must match
  OSHA's official template exactly, including column 2 `ein` where
  the December 2026 specification says `ein_number`
  (<https://www.osha.gov/injuryreporting/osha_ita_summary_data_csv_template-revised.csv>,
  <https://www.osha.gov/sites/default/files/osha_ita_csv_specifications.pdf>);
  checking the same file twice gives the same result and duplicates
  nothing, because nothing is written. A kind or encoding value the
  form never offered is refused naming the field and the typed value
  (a control character by its U+XXXX code), with 0 accepted.
- **Who must submit** electronically by March 2 (1904.41,
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.41>):
  20–249 employees in a listed industry (construction, NAICS 23, is
  listed) submit 300A data; 250+ employees required to keep records
  submit 300A data; 100+ in a listed high-hazard industry (for
  construction, NAICS 2381) also submit case data. Whether your
  establishment must submit is your determination to confirm — the
  year-end screen shows the rule and your inputs, and prepares the file
  either way.
  The ITA board (`/ita-board?year=`) reads every
  establishment for the year you enter with the year-end screen's
  own establishment and case checks: ready or not ready, summary
  present/certified/missing, recordable cases, and the first
  problem named, with a CSV of the same rows.
- **Retention and access**: keep the 300 Log, privacy list, 300A, and
  301s for 5 years following the year they cover (1904.33); employee
  access follows 1904.35 and government access 1904.40. The eCFR text
  of Part 1904 behind these rules was re-checked on 2026-12-29;
  re-check it before each year-end submission.
