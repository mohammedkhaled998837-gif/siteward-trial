# Siteward quarter fixtures — Q1 2027

Ordinary files for a quarter story: three sites already
running, Harbor Yard opening mid-February, North Depot closing in
March, the safety manager changing in March, an inspection round
returned and reworked, monthly reports issued, and a quarterly report
that reconciles to them.

## Before importing anything

1. In Settings choose: United States — OSHA 29 CFR 1904, the company
   legal name, import date format **day-first** (`DD/MM/YYYY`), hours
   **one row per worker**, and TRIR numerator **H + I + J**. Enter the
   safety manager **Layla Mansour**, effective **2027-01-01**.
2. Create three sites with exactly these names: `Riverside Tower`,
   `North Depot`, `Quarry Ridge`. For each answer: own establishment
   **yes**, first month of operation **2027-01-01** (already running
   when the quarter starts), expected duration **one year or longer**,
   log arrangement **own log**. Address/NAICS/EIN/size/type are the
   manager's own entries.
3. Import `roster-january.csv` (24 workers), then `hours-january.csv`
   (24 rows). Harbor Yard does not exist yet and must not appear in
   January's report or denominator.

## February: a site opens mid-month

Create `Harbor Yard` when it opens: first month of operation
**2027-02-16**, expected duration **one year or longer**, log
arrangement **own log**, own establishment **yes**. Import
`roster-harbor-yard.csv` (5 workers), then `hours-february.csv`
(29 rows; Harbor Yard's period is 2027-02-16 to 2027-02-28, 421 hours).
February's combined denominator includes only those 421 Harbor hours;
January is not back-filled.

## March: handover, reclassification, closure

Import `hours-march.csv` (29 rows; North Depot's period ends
2027-03-15, 613 hours). The manager handover to **Omar Haddad** is
effective **2027-03-01**. The January Riverside sutures case
(`Q1-R0` in `incidents.csv`) is reclassified in March after the
January report was issued: 4 days away and 1 restricted day were
learned late, so J becomes H. North Depot closes **2027-03-16** after
its open items are faced; its records stay in the quarter and its
300 Log stays printable, and it refuses new entries dated after
closure.

## incidents.csv

The facts and expected decision for each case, in story order.
`expected_at_issue` is the classification when that month's report is
issued; `expected_final` is the classification in the quarter report.
Only `Q1-R0` differs — that is the one caused reconciliation
difference. `Q1-NU` is saved undecided and decided (first aid only)
before closure; `Q1-N2` was learned 2027-03-13, so its 7-calendar-day
entry window (1904.29(b)(3)) is still running when closure is
attempted on 2027-03-16.

## Hours pattern

Each site-month total is split across that site's workers as evenly as
whole hours allow (base hours each, the remainder one extra hour to
the first workers), with one +8/−8 pair in full months so the rows are
not identical. The site-month totals — the numbers the rates use —
are listed in the fixture files and are not
round numbers, so a back-fill, dilution, or dropped-site mistake
changes the rates visibly.
