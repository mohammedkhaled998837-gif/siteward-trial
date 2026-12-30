# Siteward — Exposure monitoring

## Exposure monitoring

This page explains how Siteward records exposure monitoring
samples and their results.

- **Exposure monitoring** (`/exposure`): one record per sample —
  silica, noise, or any agent the manager names — with site, task
  or area, date, who sampled, worker or area sampled, the measured
  value and unit, and the limit the manager enters from the
  standard they cite in the limit-basis field (for example the
  respirable crystalline silica PEL in
  [29 CFR 1926.1153](https://www.ecfr.gov/current/title-29/section-1926.1153)
  or the noise limits in
  [29 CFR 1926.52](https://www.ecfr.gov/current/title-29/section-1926.52)),
  with its averaging period. The program holds no limit of its
  own and preselects none; a blank limit or basis is refused by
  name, never filled in. It divides measured by entered limit and
  shows the percent of limit: over the limit, at the limit
  (measured equal to the limit is not over it), or under it, with
  live counts of each. An exceedance converts into exactly one
  corrective action, linked both ways; converting again, or
  converting a sample that is not over its entered limit, is
  refused naming why. The same sample ID recorded twice is
  refused by name. Values are corrected with a reason and the old
  values stay in the sample history; withdraw and restore need a
  reason and a withdrawn sample leaves the counts. Lab results
  import as CSV with the declared columns (encoding chosen
  explicitly, UTF-8 or Windows-1256; a semicolon-delimited file
  is read with that delimiter): every error is reported at once
  with its line number and any error imports **0 rows**, so the
  same file twice never doubles a sample. Export
  (`/exposure.csv`) writes one row per sample with percent of
  limit, status, and the linked action.
  The **Exposure board** (`/exposure-board?asof=YYYY-MM-DD`)
  reads the same register per site as of a day you enter:
  standing samples over, at, and under the limit entered on
  each sample, the over share (undefined, never zero, with no
  standing sample), the latest sample, the highest percent of
  limit named by sample, over-limit samples with and without a
  linked corrective action, and agents by count. Withdrawn
  samples and samples after the day are counted apart, and a
  site with no sample by then is named. The board holds no
  limit of its own and sets no sampling frequency; the limits
  are the entered ones from the cited standards (for example
  [29 CFR 1926.1153](https://www.ecfr.gov/current/title-29/section-1926.1153)
  silica or [29 CFR 1926.52](https://www.ecfr.gov/current/title-29/section-1926.52)
  noise). Board CSV (`/exposure-board.csv?asof=YYYY-MM-DD`)
  writes one row per site with the as-of day named.
  The **Sampler board** (`/sampler-board?asof=YYYY-MM-DD`)
  reads the same register per sampler as recorded as of a day
  you enter: live samples over, at, and under the limit
  entered on each sample, the over share (undefined, never
  zero, with no live sample), agents and sites covered, the
  highest percent of limit named by sample, over-limit
  samples without a linked corrective action, and the latest
  live sample. Withdrawn samples and samples after the day
  are counted apart, and a sampler with no live sample by
  then is named. The board holds no limit of its own, sets
  no sampling frequency, and assumes no sampler quota; board
  CSV (`/sampler-board.csv?asof=YYYY-MM-DD`) writes one row
  per sampler with the as-of day named.
  The **Agent board** (`/agent-board?asof=YYYY-MM-DD`) reads
  the same register per agent as recorded as of a day you
  enter: live samples over, at, and under the limit entered
  on each sample, the over share (undefined, never zero, with
  no live sample), samplers, sites, and task areas covered,
  the highest percent of limit named by sample, over-limit
  samples without a linked corrective action, and the latest
  live sample. Withdrawn samples and samples after the day
  are counted apart, and an agent with no live sample by then
  is named. The board holds no limit of its own, sets no
  sampling frequency, and assumes no agent quota; board CSV
  (`/agent-board.csv?asof=YYYY-MM-DD`) writes one row per
  agent with the as-of day named.
  The **Exposure history board**
  (`/exposure-history-board?asof=YYYY-MM-DD`) reads the same
  sample history per event type as of a day you enter:
  converted, corrected, withdraw, and restore events dated by
  then, samples touched, the share of all events (undefined,
  never zero, with no event by then), and the latest event
  named by sample, date, and detail, with later and undated
  events counted apart; board CSV
  (`/exposure-history-board.csv?asof=YYYY-MM-DD`) writes one
  row per event type with the as-of day named.
