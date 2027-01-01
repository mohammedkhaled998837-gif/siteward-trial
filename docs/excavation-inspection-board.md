# Siteward — Excavation inspection board

## Excavation inspection board

This page explains the board that shows today's excavation
inspections across sites.

- **Excavation inspection board** (`/excavation-board`): today's
  state of every excavation over the same records as the
  Excavations page, do-not-enter first, then awaiting today's
  inspection, then cleared today, with not-yet-opened and
  withdrawn named separately and the cleared share of live
  opened excavations (`undefined` when there are none).
  [29 CFR 1926.651](https://www.ecfr.gov/current/title-29/section-1926.651)
  (k)(1) requires the daily competent-person inspection before
  work begins, and (k)(2) requires exposed employees be removed
  on a hazard finding until precautions have been taken, so a
  hazard finding is do-not-enter until a later safe inspection
  and is never also counted as awaiting. Awaiting rows name the
  days waited since the last inspection (or since opening if
  never inspected) and do-not-enter rows name the hazard age
  and findings. Today's inspection can be recorded from the
  board for each awaiting or do-not-enter excavation — result
  chosen explicitly, hazard findings named, withdrawn
  excavations refused — writing the same inspection record as
  the excavation page. Export (`/excavation-board.csv`) writes
  one row per excavation in board order with its state today
  and days; export (`/excavation-inspections.csv`) writes one
  row per recorded inspection, standing and withdrawn named.
  The excavation competent board
  (`/excavation-competent-board?asof=YYYY-MM-DD`, CSV at
  `/excavation-competent-board.csv`) reads the same daily
  inspections per competent person as recorded at a date the
  manager enters: live split safe to enter and hazard found,
  the safe share (`undefined` when none live), excavations and
  sites, and the latest live inspection, with withdrawn, on
  withdrawn excavations, and after the date counted apart; no
  inspection quota or safe-rate target is assumed.
  A competent person recorded with a respelled name (case or
  spacing) is one person on the board, under the first
  recorded spelling, and excavations and sites are counted
  the same way.
