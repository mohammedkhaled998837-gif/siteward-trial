# Training, permits, subcontractors — sample fixtures

Scenario month **April 2027**, site **Riverside Tower**. Alert date
**2027-04-01**; the 30-day alert horizon in `settings.csv` is the safety
manager's chosen setting for this fixture, not a program default and not
an OSHA period. Sources:
`docs/training-permits-subcontractors.md`.

## Files

| file | rows (excl. header) | what it proves |
| --- | ---: | --- |
| `settings.csv` | 4 | owner-chosen alert horizon, fire-watch period, permit validity policy — asked, never preselected |
| `companies.csv` | 3 | own company + 2 subcontractors |
| `workers.csv` | 9 | 4 own + 3 SteelFix + 2 VoltEdge; names in Latin letters; two date formats |
| `training.csv` | 10 | calendar-expiry, trigger-retraining, and card-expiry records side by side |
| `permits.csv` | 9 | hot work 3, confined space 2, electrical 2, lifting 2 |
| `hours-incidents.csv` | 3 | April hours and recordable cases by company |
| `training-dirty.csv` | 6 | every error at once, 0 imported |
| `permits-dirty.csv` | 6 | every error at once, 0 imported |

## Training hand count (as of 2027-04-01, horizon 30 days)

| state | count | records |
| --- | ---: | --- |
| expired | 1 | T03 forklift evaluation due 2027-03-15 (17 days ago) |
| expiring within 30 days (incl. today) | 3 | T09 first-aid card 2027-04-01, T02 crane certificate 2027-04-20, T04 respirator fit test 2027-04-25 |
| retraining trigger due | 2 | T06 scaffold type changed 2027-03-28, T07 fall-protection inadequacy observed 2027-03-30 |
| current, no alert | 4 | T01, T05, T08, T10 |
| **total** | **10** | 1 + 3 + 2 + 4 |

Fall protection (T01, T07), confined space (T05), scaffold (T06) and
signal person (T08) have **no OSHA calendar expiry** in the cited
sections; T01's 2027-05-10 date is an owner review date and must be
labelled as such, never as an OSHA expiry.

## Permits hand count

By type: hot work 3 + confined space 2 + electrical 2 + lifting 2 = **9**.
By state at month end: closed 4 (P-HW1, P-EL1, P-LF1, P-LF2) +
cancelled_retained 1 (P-CS1, confined-space completion cancelled by
the entry supervisor per 1926.1205(e)(1), retained at least 1 year
per 1926.1205(f)) +
cancelled 1 (P-HW3) + terminated 1 (P-CS2, atmosphere) +
expired-unclosed 1 (P-HW2, flagged, never auto-closed) + open 1
(P-EL2) = **9**.

## Subcontractor rates hand calculation (April 2027)

Numerator labelled H+I+J, rate = cases × 200,000 ÷ hours.

| company | hours | recordable (payroll employer) | TRIR | DART cases (H+I) | DART |
| --- | ---: | ---: | ---: | ---: | ---: |
| Own company | 3,200 | 1 (H) | 62.50 | 1 | 62.50 |
| SteelFix (sub) | 2,400 | 1 (J) | 83.33 | 0 | 0.00 |
| VoltEdge (sub) | 1,600 | 0 | 0.00 | 0 | 0.00 |
| **Site total** | **7,200** | **2** | **55.56** | **1** | **27.78** |

Attribution trap, counted once: case C2's payroll employer is SteelFix
but the own company supervises the worker day-to-day, so the case is
recorded on the own company's log (1904.31) while the payroll-company
view still shows it under SteelFix. Log view: own 2, SteelFix 0,
VoltEdge 0. Payroll view: own 1, SteelFix 1, VoltEdge 0. Site total is
2 in both views — never 3.

## Dirty files — expected errors, all at once, 0 imported

`training-dirty.csv` (line numbers incl. header = line 1):
line 2 empty worker_id; line 3 unknown worker W99; line 4 expiry before
training date; line 5 duplicate record_id T01 (already in file);
line 6 calendar expiry claimed for fall protection with source "OSHA"
(no such period — must be relabelled owner review or rejected);
line 7 training date `13/02/2027` under a month-first chosen format
(never reinterpreted). Expected: 6 errors, 0 imported.

`permits-dirty.csv`: line 2 empty permit_id; line 3 end before start;
line 4 confined-space permit with no attendant; line 5 hot-work permit
closed before fire-watch end; line 6 duplicate permit_id P-HW1;
line 7 lifting permit with operator whose crane certificate expired
before the lift date. Expected: 6 errors, 0 imported.
