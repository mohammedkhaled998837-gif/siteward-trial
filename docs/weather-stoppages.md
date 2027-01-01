# Siteward — Weather stoppages

## Weather stoppages

This page explains how work stopped because of the weather
is recorded against the threshold in your site plan.

- **Weather stoppages** (`/weather-stops`): one record per stop —
  site, condition as written, the value as measured with its unit,
  the threshold **you enter** from your site plan with its basis,
  and the comparison direction you choose (stop at or above, or at
  or below, the threshold); nothing is preselected. No federal
  paragraph sets one weather threshold for all construction work —
  wind, lightning, rain and snow limits live in site plans, crane
  charts and equipment manuals — so the threshold and basis are
  yours to enter; OSHA weather-emergency guidance is at
  https://www.osha.gov/emergency-preparedness/weather . The
  register computes threshold met or not, duration minutes and
  worker-minutes from the stopped/resumed times and workers
  affected; a precautionary stop that did not reach its threshold
  is named threshold not met, not hidden. A stop still in effect
  is named still stopped and adds no minutes until resumed from
  the screen. A stop from before today that was never resumed is
  also named on Today the next morning, with its work, site,
  stopped time, decider and workers affected, until a resume is
  recorded; a stop from today stays on the register only. The same stop resubmitted under a new ID — same
  site, condition, work stopped and stopped time as a live
  stop — is refused naming the recorded stop, so its minutes
  and worker-minutes are never counted twice; a withdrawn stop
  no longer blocks re-recording, and restoring it beside the
  live stop that replaced it is refused naming that stop. The same stop ID twice, a blank threshold, an
  unchosen comparison and resuming before stopping are refused by
  name. A stop already resumed cannot be resumed again from a
  stale screen; the refusal names the recorded resumed time, and
  changing it goes through the correction form with a reason.
  Work resumed before its site opened or after it closed is
  refused naming the site and the opening or closure date, at
  recording, resuming, correcting the resume and restoring.
  Restoring a stop that began before its site opened or after
  it closed is likewise refused naming the site and that date,
  even when work never resumed; the stop stays withdrawn.
  Correcting measured/threshold/stopped/resumed keeps old → new
  with a reason — a mistyped stopped time is corrected on the
  stop screen and the duration moves with it, still inside the
  site's life, never after the resume or into an identical live
  stop — and resending the values already recorded is
  refused by name with nothing stored, named on the list, the
  detail and the CSV
  `correction_note` column, and a decider-name typo is corrected
  the same way from the stop screen, old name and reason named,
  with the measured value, threshold and times standing; like
  every correction here it is dated on or before today, never
  after it;
  withdraw/restore need a reason and a withdrawn
  stop leaves the totals until restored; both events stay named
  with reason and actor in the correction history on the detail
  and in the CSV, so a restored stop never reads as if it was
  never withdrawn. Stops export as CSV
  (`/weather-stops.csv`) with threshold met, duration and
  worker-minutes per row. The **Weather board**
  (`/weather-board?asof=YYYY-MM-DD HH:MM`) reads weather stops
  per site at the moment you enter: threshold met and not met
  by each stop's entered threshold and comparison, still
  stopped at that moment (a resume after it still counts as
  stopped then) and resumed by then, stopped minutes and
  worker-minutes up to the moment and never past it, the
  threshold-met share (undefined for a site with no live
  stop), and the oldest still stop by name with its elapsed
  minutes; withdrawn stops are counted apart, stops started
  after the entered moment enter no live count, and the board
  CSV (`/weather-board.csv?asof=YYYY-MM-DD HH:MM`) writes one
  row per site with the as-of moment in every row and
  formula-leading cells escaped.
  The **Decider board**
  (`/decider-board?asof=YYYY-MM-DD HH:MM`) reads the same
  register per decider as recorded at the moment you enter:
  live stops split threshold met and not met by each stop's
  entered threshold and comparison, still stopped and resumed,
  stopped minutes and worker-minutes up to the moment, the
  threshold-met share (undefined where a decider has no live
  stop), sites, the oldest still stop and the latest live
  stop; withdrawn stops and stops started after the moment are
  counted apart, deciders with no live stop are named, and
  the board CSV (`/decider-board.csv?asof=YYYY-MM-DD HH:MM`)
  writes one row per decider with the as-of moment in every
  row. A decider typed with different case or spacing is the
  same decider and counts once, under the spelling first
  recorded. No threshold, decider quota, or share target is
  assumed.
