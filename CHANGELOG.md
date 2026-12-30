# Changelog

All notable changes to Siteward are recorded here. Dates are the
real dates changes were made.

## Unreleased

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
