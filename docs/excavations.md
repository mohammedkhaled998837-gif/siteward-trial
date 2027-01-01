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
  do-not-enter and never-inspected are counted and named, and a
do-not-enter excavation stays named on Today with its findings
until a later safe inspection, even when the hazard was found
today. The
  same excavation ID twice is refused by name, and so is
  registering the identical live excavation under a new ID
  (same site, location, depth, protective system, detail,
  opened date and notes; a withdrawn excavation does not
  block re-recording, and correcting or restoring into an
  identical live excavation is refused the same way), and so is
  resubmitting the identical standing inspection (same date,
  competent person, result, findings, precautions and notes;
  correcting the competent person into, or restoring into, an
  identical standing inspection is refused the same way);
  a withdrawn inspection does not block re-recording it. An
  excavation opened, or a daily inspection dated, before its
  site opened or after it closed is refused naming the site and
  that date; an excavation opened after today is refused naming
  the date and today, since the trench was dug on a day that
  happened and an inspection dated today must be recordable
  against it. Closing a site before a standing excavation or
  inspection is refused naming it. Restoring an excavation
  opened outside its site's life (for example after the site
  closed) is refused naming the site and the closure date, and
  the excavation stays withdrawn; restoring an excavation
  whose standing inspection is dated outside its site's life
  is refused the same way, so the inspection does not revive
  with the excavation. Restoring a daily inspection
  dated outside its site's life is refused the same way, and
  the inspection stays withdrawn. Restoring an inspection onto
  its withdrawn excavation is likewise refused naming the
  excavation, so no inspection stands live on a withdrawn
  excavation or revives with it unasked; restore the excavation
  first, then the inspection.
  Inspection
  withdraw/restore, competent-person name correction on a
  standing inspection (every correction's old -> new and its
  reason kept, a later correction never erasing an earlier
  one, result and date standing), excavation correction (every correction's old -> new
  location, depth, system and opened date kept on the record, a later
  correction never overwrites an earlier one; a corrected opened
  date must still fall inside the site's life and not after the
  earliest standing inspection, so a mistyped opened date can be
  fixed on the screen instead of stranding the inspections dated
  before it) and excavation
  withdraw/restore all need a reason from the screen, and each
  excavation and inspection withdraw and restore stays named
  with its reason, actor and date in the correction history on
  the screen and in the CSV, whose withdraw_reason column names
  the standing reason while withdrawn. A
  correction sent with the values already recorded changes
  nothing, so it is refused by name and no history row is
  written. Export
  (`/excavations.csv`) writes one row per excavation with last
  inspection, result, findings, status and correction_note.
