# Changelog

All notable changes to Siteward are recorded here. Dates are the
real dates changes were made.

## 0.2.1 — 2027-01-01

- Today puts overdue work first, then work due today. Open the count
  below the list to see which checks have nothing waiting.
- Eight keyboard-accessible menus lead to the main pages. Open a page's
  boards below the menu. The current page is underlined.
- The Hours delete button now shows the warning in plain English.
- Quarterly and annual reports identify the site for each correction.
  A moved case leaves one site and enters the other. New issued copies
  keep the reconciliation as it stood at issue.
- Reports and readable CSV downloads show at most two decimal places
  for hours. Rates still use the full amount. Earlier issued reports
  keep their original figures and wording.
- The worked examples use Latin letters for people and companies.

## 0.2.0 — 2027-01-01

- Something that has already happened (an injury, a training, an
  inspection, a closing) is refused when dated after today; plans and
  due dates stay open to the future.
- Error reporting to an outside service is optional and off unless
  its address is set; an injured person's name is never sent.
- Cross-month hours periods are allocated only by the method chosen
  in Settings (split by calendar days, counted whole in the start
  month, or hours supplied ending at month end); reports name the
  method and flag cross-month periods instead of silently counting
  the whole period in its start month.
- Unexpected errors are logged locally beside the database with
  method, path and traceback; worker/injured-person names are
  redacted and query strings/form fields are not logged.
- Continuous integration (lint, format check, type check,
  dependency and duplication checks, tests with a coverage floor on Python 3.10/3.11/3.12/3.13), LICENSE,
  SECURITY.md and a pinned development lockfile.

## 0.1.0 — 2026-12-29

- First tagged release: site safety records with inspections,
  corrective actions, OSHA 300/300A/301 recordkeeping, TRIR/DART
  rates, ITA files, training/permits, and monthly/quarterly/annual
  and owner reports issued as frozen versions.
