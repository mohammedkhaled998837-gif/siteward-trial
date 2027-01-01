# Siteward — Rates

## Rates

This page explains how Siteward calculates the injury and illness
rates it shows beside the case counts and hours behind them.

    rate = (number of cases × 200,000) ÷ total hours worked

200,000 hours is 100 full-time workers (40 hours × 50 weeks). DART
counts cases with days away, restriction, or transfer (columns H + I).
Beside the DART rate the month-end report and its CSV (`days_away_cases`,
`dafw_rate`) show the DAFW rate: days-away
cases only (column H, with or without later restriction)
× 200,000 ÷ hours worked, the case type BLS publishes beside
DART (<https://www.bls.gov/news.release/archives/osh_01222026.pdf>);
the death, restricted-only and other recordable cases never
enter it, undefined at zero hours, never 0, and no good/bad
band is built in. Beside it the same report and CSV (`restricted_cases`,
`restricted_rate`) show the restricted
rate: job-transfer-or-restriction-only cases (column I)
× 200,000 ÷ hours worked, the other case type BLS publishes
beside DART, so DAFW plus restricted is the DART rate; the two
parts are rounded in cents by largest remainder (a tie goes to
DAFW, the first printed line) so the printed parts sum to the
printed DART rate, so a part can differ by 0.01 from rounding it
alone — for example at 30,000 hours with one H case and one I
case each part is exactly 6.666…, and the report prints
DAFW 6.67 + restricted 6.66 = DART 13.33, not 6.67 + 6.67; the
death, days-away and other recordable cases never enter it,
undefined at zero hours, never 0, and no good/bad band is
built in. Beside them the month-end report and its CSV (`lost_time_cases`,
`ltifr`) show the LTIFR (lost-time injury frequency rate) clients
outside the US ask for: fatalities plus days-away cases (columns
G + H) × 1,000,000 ÷ hours worked, the per-million-hours frequency
base of the ILO 16th ICLS resolution (1998); restricted (I) and other
recordable (J) cases are excluded. Lost-time definitions differ by
country, so the numerator is named in the row itself; undefined at
zero hours, never 0, and no good/bad band is built in.
Beside it the same report and CSV (`trifr`) show the TRIFR (total
recordable injury frequency rate): the same numerator you chose for
TRIR × 1,000,000 ÷ hours worked, on the same per-million-hours base;
when the numerator is not chosen and deaths exist, both numerators
are shown as for TRIR and the CSV says so instead of guessing.
Undefined at zero hours, never 0, and no good/bad band is built in.
The severity rate puts the days themselves over the same base:
severity rate = (days away + restricted days, columns K + L) × 200,000
÷ total hours worked, shown beside TRIR/DART on the month-end report
and its CSV (`severity_days`, `severity_rate`); undefined at zero
hours, never 0, and no good/bad band is built in. Beside it the
median DART days per case (columns K + L over the H + I cases, CSV
`median_dart_days`) shows the typical case length, the median BLS
uses to summarise how long cases last (<https://www.bls.gov/iif/nonfatal-injuries-and-illnesses-tables/soii-case-and-demographic-characteristics-historical-data/days-of-job-transfer-or-restriction.htm>);
undefined when there is no DART case, never 0. Beside it the
mean DART days per case (columns K + L over the H + I cases, CSV
`mean_dart_days`) shows the average case length, the mean BLS
publishes in the same table, so a few long cases are not hidden
behind the median; undefined when there is no DART case, never 0.
The near-miss rate beside TRIR/DART is live near-miss reports reported
in the period × 200,000 ÷ hours worked, on the month-end screen and
the report CSV (`near_misses`, `near_miss_rate`); hazard reports and
withdrawn reports are excluded, a near miss never enters TRIR or
DART, and a report withdrawn because the event was upgraded to a
recordable case names that reason on the reports list, so the event
is counted once as the case and not again as a near miss. At zero
recorded hours the rate is undefined, never 0, with
the count still shown. No near-miss band or target is built in. The same report
also shows rolling 12-month TRIR and DART rate over the 12 months
ending at the period end (for example a period ending 2027-04-30
reads 2026-05-01 to 2027-04-30, window stated on screen and in the
CSV as `rolling12_start`/`rolling12_end` with `rolling12_hours`,
`rolling12_recordable_cases`, `rolling12_dart_cases`,
`rolling12_trir`, `rolling12_dart_rate`), on the same 200,000-hour
base with the same chosen TRIR numerator; undefined at zero window
hours, never 0.
TRIR counts recordable cases with the numerator you chose in
Settings: H + I + J, or G + H + I + J if you chose to include deaths (column
G) in the headline rate. Until you choose, the report shows
both numerators, labelled, whenever there is a death, and deaths are
always shown separately. Every rate on this page is printed to two
decimal places; an exact half cent rounds to the even cent (half-even),
so 10.425 prints as 10.42 and 10.435 prints as 10.44,
except that the printed DAFW and restricted parts are allocated in
cents as described earlier so they sum to the printed DART rate.
The report always shows hours and case counts beside the rates.

## Reading hours

Reports, printed copies and readable CSV files show whole hours without
a decimal point and fractional hours to at most two decimal places.
For example, 3 days of a 31-day period with 100 hours gives 9.68 hours
on screen. With one case, the rate is 20,666.67 because the calculation
uses 300 ÷ 31 hours. The allocation notice balances its rounded parts
against the entry total. The Hours edit field keeps the original value
so saving an entry cannot round it by accident. Previously issued copies
and agency files keep their original formats.

## Sources

<https://www.osha.gov/sites/default/files/OSHA-RK-Forms-Package.pdf> and
<https://www.bls.gov/iif/overview/compute-nonfatal-incidence-rates.htm>.
