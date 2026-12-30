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
  close, never shown as covered. The same product identifier
  present twice at one site is refused by name. Correct a present
  chemical's identifier, manufacturer, hazard wording, work area,
  quantity, unit or SDS access place from the same screen, with a
  written reason; the old and new values are kept in the audit
  log, and a removed chemical must be restored before it can be
  corrected. Remove a chemical from the site with its date and
  reason, and restore it from the same screen. No rule in 1910.1200 sets quantities, units, storage
  places, hazard wording, or an SDS revision-age limit, so the
  program invents none: you copy those from the container and the
  SDS and choose the unit.
- **Import/export:** import the inventory as CSV with columns
  `site,product_identifier,manufacturer,hazard_wording,work_area,quantity,unit,sds_revision_date,sds_accessible_at`
  (encoding chosen explicitly, UTF-8 or Windows-1256; a
  semicolon-delimited file is read with that delimiter). Every
  error is reported at once with its line number — unknown site,
  empty product identifier or work area, a quantity that is not a
  number, a duplicate product identifier — and any error imports
  **0 rows**. Imported rows carry no SDS file, so each shows as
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
  to the board totals.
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
  formula-leading cells escaped.
