# Siteward — Heat-plan checks

## Heat-plan checks

This page explains how Siteward checks water, shade, rest
and emergency response against the site heat plan.

- **Heat-plan checks** (`/heat-plan`): one check per site,
  date and shift against the site heat plan — water, shade,
  rest and emergency response, each chosen ready or not ready
  as found, with nothing preselected. The source is the same
  OSHA water/rest/shade guidance as the heat readings
  ([OSHA, water/rest/shade](https://www.osha.gov/heat-exposure/water-rest-shade)):
  guidance, not a federal heat standard — no federal heat
  standard sets a water quantity, a shade area or a rest
  interval here, so readiness is judged against your own plan
  and no quantity is invented. A check with any element not
  ready must name the corrective action; the list counts live
  checks, all-ready checks, checks with gaps and the gap count
  per element, with the all-ready share undefined when there
  are no live checks. A second live check for the same site,
  date and shift is refused by name, however the shift is
  respelled with different spacing or case, and a check ID
  already recorded is refused naming the recorded spelling,
  however the ID itself is respelled. Correct, withdraw and
  restore need a reason from the screen, corrections keeping
  old -> new; restoring a check dated outside its site's life
  (for example after the site closed while the check stood
  withdrawn) is refused naming the site and the closing date,
  and the check stays withdrawn. A correction submitted with
  the recorded values unchanged is refused by name and writes
  no history. Checks
  export as CSV (`/heat-plan.csv`), one row
  per check with each element's status and the correction
  history in a `correction_note` column, so corrected values
  never read as the first record. An open site with
  workers on its roster and no live check recorded for today
  is named on the Today morning list with its worker count
  and last check date until today's check is recorded.
  A check that found an element not ready stays named on
  Today in its own card — the latest live check per site and
  shift, with the gap elements and its corrective action —
  until a later all-ready check for that site and shift
  stands, so recording a check with gaps never reads as a
  clean morning list.
  The **Heat-plan board** (`/heat-plan-board`) reads the same
  checks per site at a date you enter: live checks by then,
  all-ready, with gaps and the gap count per element, the
  all-ready share (undefined for a site with no live check by
  then, named as such), and the latest live check with its gaps
  named; withdrawn checks count apart and checks after the date
  enter no count. Without a date it shows live counts only and
  the share is undefined. It exports as CSV
  (`/heat-plan-board.csv`) with the as-of date in every row.
  The **Heat-plan checker board** (`/heat-plan-checker-board`)
  reads the same checks per checker as recorded at a date you
  enter: live checks split all-ready and with gaps, the gap
  count per element, the all-ready share (undefined with no
  live check by then), sites and shifts covered, and the
  latest live check with its gaps named; withdrawn checks and
  checks after the date count apart, and no checking quota or
  all-ready target is assumed. A checker recorded under a
  respelled name (different case or spacing) is one checker,
  shown under the first recorded spelling. It exports as CSV
  (`/heat-plan-checker-board.csv`) with the as-of date in
  every row.
  The **Hours board** (`/hours-board`) reads the same hours
  entries the incident rates read as their denominator, per
  site at a date you enter: only periods ended by then are
  counted complete, a period spanning the date is named in
  progress and never pro-rated, and each site's share of the
  counted hours is undefined when no hours are counted for it.
  Without a date it shows entry counts only. It exports as CSV
  (`/hours-board.csv`) with the as-of date in every row.
  On this and the other boards, a line or CSV column labelled
  `do_not_add` or `overlap` counts people, sites, or cases
  already counted in another line: the header counts each once,
  so those per-row counts must not be added together.
