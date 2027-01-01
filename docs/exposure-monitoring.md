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
  corrective action, linked both ways; converting again,
  converting a sample that is not over its entered limit, or
  converting with a due date before the sample was taken is
  refused naming why, and nothing is converted. Converting
  into an identical open action (same title, site, owner and
  due date) is refused naming that action unless separate work
  is ticked with a reason, exactly as creating it by hand.
  Converting due after the site closed is refused naming the site
  and closure date, as creating the action by hand is; due on the
  closure day itself stands. A live sample
  over its entered limit with no live corrective action linked
  (never converted, or its action later withdrawn) stays named
  on Today, with its measured value, entered limit, percent of
  limit and the withdrawn action named where there is one, until
  a live action carries it, it is corrected to not over, or it
  is withdrawn. The same sample ID recorded twice is
  refused by name — including the same ID respelled with
  different case or spacing, on the screen and in a lab CSV,
  naming the standing spelling — and so is the identical live sample
  resubmitted under a new ID, naming the standing sample, so
  one measurement never counts twice; a withdrawn sample does
  not block re-recording, and correcting a sample into an exact
  copy of another standing sample is refused naming that sample,
  so the correction door cannot double the counts either.
  Sampler, sampled date and values are corrected with a
  reason; a corrected sampled date is refused blank, invalid,
  after today, outside the site's life, into an identical
  standing sample, or after its converted action's due date,
  naming why, and the old date stays in the sample history.
  Corrected measured or limit figures carry into the
  converted action's description while it still stands as the
  exact conversion copy, so the owner is never chased with
  superseded numbers, and a description rewritten by hand is
  left alone. The old sampler and values stay in the sample
  history, named with the correction
  date on the list and in the CSV correction note, so a copy
  issued before the correction keeps its issued figures and the
  current surfaces never rewrite silently; withdraw and restore need a
  reason, a correction, withdraw or restore dated after today
  is refused naming the date and today, a withdrawn sample
  leaves the counts, and a sample
  converted to a corrective action cannot be withdrawn while that
  action stands — the action is withdrawn on its own screen first,
  so the sample and the work stay linked — and it cannot be
  corrected to not over its entered limit while that action is
  still open, refused naming the sample, the corrected values and
  the action; close or withdraw the action first. A correction
  staying over the limit, and any correction after the action is
  closed or withdrawn, stands as before. Every withdraw
  and restore stays named with its reason, actor, and date on the
  list and in the CSV correction note, so a restored sample never
  reads as never withdrawn. Restoring a sample dated outside its
  site's life (for example after the site closed) is refused
  naming the site and the closure date, and the sample stays
  withdrawn. Lab results
  import as CSV with the declared columns (encoding chosen
  explicitly, UTF-8 or Windows-1256; a semicolon-delimited file
  is read with that delimiter): every error is reported at once
  with its line number and any error imports **0 rows**, so the
  same file twice never doubles a sample, and the identical
  measurement twice in one file under two sample IDs is refused
  by line naming the earlier sample, so one measurement never
  counts twice from a single lab file either. Export
  (`/exposure.csv`) writes one row per sample with percent of
  limit, status, and the linked action.
  The **Exposure board** (`/exposure-board?asof=YYYY-MM-DD`)
  reads the same register per site as of a day you enter:
  standing samples over, at, and under the limit entered on
  each sample, the over share (undefined, never zero, with no
  standing sample), the latest sample, the highest percent of
  limit named by sample, over-limit samples with and without a
  linked corrective action, and agents by count (an agent name
  respelled with different case or spacing is the same agent,
  never two lines splitting its count). Withdrawn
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
  per sampler with the as-of day named. A sampler typed again
  with different case or spacing is the same sampler on this
  board, and a respelled agent or site counts once in its row.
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
  agent with the as-of day named. An agent typed again with
  different case or spacing is the same agent on this board,
  and a respelled sampler, site, or task area counts once in
  its row.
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

Correcting a sample with the values already recorded is
refused by name and writes no history line.
