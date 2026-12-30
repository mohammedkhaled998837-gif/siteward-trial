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
  the screen. The same stop ID twice, a blank threshold, an
  unchosen comparison and resuming before stopping are refused by
  name. Correcting measured/threshold/resumed keeps old → new
  with a reason; withdraw/restore need a reason and a withdrawn
  stop leaves the totals until restored. Stops export as CSV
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
  row. No threshold, decider quota, or share target is
  assumed.
