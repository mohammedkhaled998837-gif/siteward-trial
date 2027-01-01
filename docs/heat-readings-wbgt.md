# Siteward — Heat readings (WBGT)

## Heat readings (WBGT)

This page explains how Siteward records measured heat
readings and the work and rest schedule entered for the site.

- **Heat readings** (`/heat`): OSHA's heat guidance is
  guidance, not a federal heat standard — no federal heat
  standard sets a WBGT limit or work/rest minutes here
  ([OSHA, water/rest/shade](https://www.osha.gov/heat-exposure/water-rest-shade):
  rest breaks lengthen as heat stress rises, and NIOSH and
  ACGIH recommend work/rest cycles as a function of workload
  and WBGT). So the schedule is the manager's: schedule
  bands are entered from the site heat plan — WBGT at or
  above, work minutes and rest minutes dividing the hour
  (the two must add to 60), and the action — with nothing
  preselected. Each reading records site, area, measured-at,
  WBGT and unit (C or F as entered), workload as assessed,
  the clothing adjustment as entered (an explicit 0, never
  a blank filled in), and who measured. Effective WBGT is
  measured WBGT plus the adjustment, computed with Decimal;
  the reading takes the highest entered band for that site
  and unit at or below its effective WBGT, and a reading
  below the lowest band entered is named as such with no
  schedule invented for it. A second live band at the same
  site, unit and threshold is refused, so a reading is
  never counted under two bands. A band whose rest minutes
  would fall as the WBGT threshold rises against a standing
  band for the same site and unit is likewise refused naming
  both bands, at recording and at restore, so a row typed
  from the wrong line of the heat plan never shows the crew
  less rest at the higher temperature; equal rest at a
  higher threshold stands. The identical live reading
  resubmitted under a new id is refused naming the standing
  reading, so one measurement is never counted twice; a
  withdrawn reading does not block re-recording it, and
  correcting a reading into a standing one or restoring it
  beside its identical re-recording is likewise refused
  naming the standing reading, so the corrected or restored
  reading stands as it was. A reading
  measured before its site opened or after it closed is
  refused naming the site and the opening or closure date,
  and closing a site earlier than a standing reading is
  refused naming that reading. Restoring a withdrawn reading
  measured outside its site's life is refused the same way,
  so the reading stays withdrawn. A reading measured after
  today is refused naming the measured moment and today, at
  recording and at restore, so today's counts and work/rest
  schedule never rest on a measurement not yet taken.
  Correcting a reading's
  WBGT, adjustment, measurer's misspelled name or mistyped
  measured moment keeps
  old -> new with reason, actor
  and date on the list, the detail page and the CSV, and
  re-matches the band; resubmitting the recorded values is
  refused by name and writes no history. A CSV issued before the correction
  keeps the figures it was issued with. Withdraw and
  restore of readings and bands need a reason from the screen;
  a correction, withdraw or restore dated after today is
  refused naming the date and today, so a band or reading
  never leaves or rejoins the counts before the event
  exists,
  and a band's withdraw and restore events accumulate with
  reason, actor and date on its row, so a restored band still
  names every withdrawal. Readings export as CSV
  (`/heat.csv`), one row per reading with effective WBGT,
  band, work/rest minutes and correction note. Withdrawing a
  reading and restoring it each append their reason, actor and
  date to that correction note, so a restored reading still
  names every withdrawal and restore on its page and in the
  CSV. The **heat board**
  (`/heat-board?as_of=YYYY-MM-DD HH:MM`) reads the same
  register per site at the moment the manager enters: live
  readings in a band and below the lowest band entered or
  with no band entered, the in-band share (undefined with no
  live reading), and the latest live reading with its
  effective WBGT and band work/rest; withdrawn readings and
  readings measured after the moment enter no live count,
  and the board exports as CSV with the moment in every row.
  The **measurer board** (`/measurer-board?as_of=YYYY-MM-DD
  HH:MM`) reads the same register per measurer as recorded at
  the moment the manager enters: live readings in a band and
  below the lowest band entered or with no band entered, the
  in-band share (undefined with no live reading by then),
  sites and areas, the highest live effective WBGT per unit,
  and the latest live reading; withdrawn readings and
  readings measured after the moment enter no live count. A
  measurer typed with different case or spacing is the same
  measurer and counts once, under the spelling first recorded.
  No measurer quota is assumed, and the board exports as CSV
  (`/measurer-board.csv`) with the moment in every row.
