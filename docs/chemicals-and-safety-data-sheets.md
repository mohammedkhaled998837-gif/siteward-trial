# Siteward — Chemicals and safety data sheets

## Chemicals and safety data sheets

This page explains how Siteward records hazardous chemicals and
their safety data sheets at each site.

- **Chemicals & SDS** (`/chemicals`): the list of hazardous
  chemicals known to be present, by site and work area, using the
  product identifier referenced on the safety data sheet — the list
  the written hazard communication program must include, for the
  whole workplace or by work area
  ([29 CFR 1910.1200(e)(1)(i)](https://www.govinfo.gov/content/pkg/CFR-2023-title29-vol6/pdf/CFR-2023-title29-vol6-sec1910-1200.pdf)).
  Register each substance with its manufacturer/supplier and hazard
  wording copied from the SDS, its work area or storage place, the
  quantity and unit as you count them, the SDS revision date as
  printed, and where the SDS is accessible; attach the SDS file
  itself, because the employer must have an SDS in the workplace
  for each hazardous chemical used (1910.1200(g)(1)), readily
  accessible to employees in their work areas during each work
  shift (1910.1200(g)(8)). A present chemical with no SDS file
  attached is counted and named as **SDS missing** — a gap to
  close, never shown as covered. A revised SDS replaces the
  older sheet from the same screen: the current revision date is
  named on the list, the replaced filename and revision stay in
  the audit log, and uploading a sheet older than the recorded
  revision — or a sheet with no revision date while one is
  recorded — is refused by name with nothing saved, whether or
  not a file is attached yet: the recorded revision binds from
  registration or import, so the SDS-missing gap is never closed
  by a superseded sheet. The same product identifier
  present twice at one site is refused by name, including the same
  identifier respelled with invisible characters, extra spacing or
  different case; a removed chemical does not block registering it
  again. Correct a present
  chemical's identifier, manufacturer, hazard wording, work area,
  quantity, unit, SDS revision date, SDS access place or container expiry date (copied
  from the container as printed, where it has one; no expiry
  interval is assumed) from the same screen, with a
  written reason; the old and new values are kept in the audit
  log; a removed chemical can be corrected the same way and
  stays removed, with its removed date and reason standing,
  including a removed batch standing beside a present batch of
  the same product — the duplicate-present refusal binds present
  rows only. A present chemical expiring today, or past its
  entered container expiry date, stays named on the morning list
  until it is removed or replaced. Remove a chemical from the site with its date and
  reason, and restore it from the same screen; each removal
  and restore stays named with its date and reason on the
  screen and in the CSV correction note. A chemical is not
  registered present, restored, or removed dated outside its
  site's life; the refusal names the site and its opening or
  closure date. No rule in 1910.1200 sets quantities, units, storage
  places, hazard wording, or an SDS revision-age limit, so the
  program invents none: you copy those from the container and the
  SDS and choose the unit. A quantity of zero is none of it on
  site, so it is never registered, imported, corrected or restored
  as present — remove it from the site when the last of it is
  gone; a removed chemical may stand at zero as its history, and
  a blank quantity stays unknown.
- **Import/export:** import the inventory as CSV with columns
  `site,product_identifier,manufacturer,hazard_wording,work_area,quantity,unit,sds_revision_date,sds_accessible_at`
  (encoding chosen explicitly, UTF-8 or Windows-1256; a
  semicolon-delimited file is read with that delimiter). Every
  error is reported at once with its line number — unknown site,
  empty product identifier or work area, a quantity that is not a
  number, a duplicate product identifier — and any error imports
  **0 rows**. The identical removed row twice in one file is a
  duplicate too: the second copy is refused by line and the
  removal history is never doubled, while a removed row with
  different details is a distinct batch and imports — container
  expiry date and removal history count as details, so two removed
  batches alike in quantity but expiring on different dates both
  stand. Imported rows carry no SDS file, so each shows as
  SDS missing until its file is attached. Export
  (`/chemicals.csv`) writes the same columns plus `sds_on_file`
  (yes/no), the SDS filename, and the status.
- **Chemical storage board** (`/chemical-board`): the same
  register grouped by site and storage place as entered — the
  chemical list by work area (1910.1200(e)(1)(i)) — with each
  place's present count, its SDS-missing chemicals named
  ((g)(1), (g)(8)), and quantity totals per entered unit, never
  added across units; a chemical with no quantity entered claims
  no total. Removed chemicals are counted apart and enter no
  place or total. No storage limit is claimed, because
  1910.1200 sets none for quantities or storage places. Board
  CSV (`/chemical-board.csv`) writes one row per place and unit
  total, with formula-leading cells escaped;
  counts appear on the first CSV row per storage place only;
  later unit rows leave them blank, so the count columns sum
  to the board totals. A respelled storage place or unit is the
  same place or unit, counted once under the first spelling
  recorded.
- **SDS access board** (`/sds-board`): the same register grouped by
  site and the SDS access point as entered — an SDS in the
  workplace for each hazardous chemical used (1910.1200(g)(1)),
  readily accessible in work areas during each shift ((g)(8)) —
  with each point's present count, SDS on file, SDS-missing
  chemicals named, on-file share, and oldest entered SDS revision.
  A present chemical with no access point entered is named as a
  gap, never counted as accessible; removed chemicals are counted
  apart. No SDS expiry or review interval is claimed, because
  (g)(1)/(g)(8) set none here. Board CSV (`/sds-board.csv`) writes
  one row per access point, with formula-leading cells escaped.
  A respelled access point at the same site is the same point,
  counted once.
- **Container label board** (`/label-board`): the same register
  grouped by site and work area as entered, checking the
  workplace-label information the register holds — each container
  of hazardous chemicals in the workplace labeled, tagged, or
  marked with the product identifier and words, pictures, or
  symbols giving at least general hazard information
  (1910.1200(f)(6)(ii)), or the shipped-label elements
  ((f)(6)(i)) — with each area's present count, hazard wording
  entered, hazard wording missing named, and entered share. The
  board reads entered wording only; it cannot see the physical
  container, so it never claims a container is labeled: walk the
  area and check the containers, and correct the wording on the
  chemicals screen. Removed chemicals are counted apart. Board
  CSV (`/label-board.csv`) writes one row per work area, with
  formula-leading cells escaped. A work area respelled with
  different case or spacing is the same area, counted once under
  its first entered spelling.

- Correcting a chemical record keeps every correction named
  old -> new with its reason on the chemicals screen and in the
  `correction_note` column of the inventory CSV, so corrected
  values never read as first recorded; re-importing the export
  keeps the note. A correction submitted with the values already
  recorded is refused by name and writes no history line.
