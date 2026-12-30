# Siteward — Excavations

## Excavations

This page explains how Siteward records excavations and their
inspections.

- **Excavations** (`/excavations`): one record per excavation —
  site, location, the depth in feet as measured, the protective
  system in place, and the opened date; nothing is preselected
  and a blank depth or system is refused by name.
  [29 CFR 1926.651](https://www.ecfr.gov/current/title-29/section-1926.651)
  (k)(1) requires daily inspections of excavations, adjacent
  areas and protective systems by a competent person, before
  work begins and as needed throughout the shift, and after
  every rainstorm or other hazard-increasing occurrence;
  (k)(2) requires exposed employees be removed where the
  competent person finds evidence of a possible cave-in,
  protective-system failure, hazardous atmosphere or other
  hazardous condition, until precautions have been taken.
  [29 CFR 1926.652](https://www.ecfr.gov/current/title-29/section-1926.652)
  (a)(1) requires each employee in an excavation be protected
  from cave-ins by an adequate protective system — sloping or
  benching under (b), shoring or shielding under (c) — except
  entirely in stable rock ((a)(1)(i)) or less than 5 feet deep
  where a competent person finds no indication of a potential
  cave-in ((a)(1)(ii)); recording no system at 5 feet or more
  is refused by name. Each daily inspection is recorded with
  the competent person and an explicit safe-to-enter or
  hazard-found result; a hazard finding names the evidence and
  flags the excavation do-not-enter until a later safe
  inspection. Live excavations not inspected today,
  do-not-enter and never-inspected are counted and named. The
  same excavation ID twice is refused by name. Inspection
  withdraw/restore, excavation correction (old -> new depth
  and system kept on the record) and excavation
  withdraw/restore all need a reason from the screen. Export
  (`/excavations.csv`) writes one row per excavation with last
  inspection, result, findings and status.
