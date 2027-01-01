# Siteward — Job hazard analyses

## Job hazard analyses

This page explains how Siteward records a job hazard
analysis for a task, step by step.

- **Job hazard analyses** (`/jha`): one analysis per task at a site.
  The job is broken into steps in order; each step names its hazard,
  the control kind chosen from the hierarchy of controls (elimination,
  substitution, engineering, administrative, PPE), the controls
  themselves, and who is responsible — OSHA's job hazard analysis
  guidance: select the job, analyze its steps, look for and describe
  hazards, select/install/maintain/review controls, then review the
  analysis and update it as the job changes
  (<https://www.osha.gov/sites/default/files/Job_Hazard_Analysis_Worksheet.pdf>,
  <https://www.osha.gov/sites/default/files/activities_safety_in_5_jha.pdf>).
  A draft needs at least one step before a named reviewer can review
  it, and sign-off needs that review first; the sign-off records the
  site, the person signing, and the date — the written-certification
  fields of 29 CFR 1910.132(d)(2) where a PPE hazard assessment
  applies
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.132>).
  No source sets a review period for a job hazard analysis, so the
  manager enters the review-due date and nothing is preselected; an
  analysis past that date is flagged overdue review on the list,
  never auto-closed, and stays named on the Today morning list
  with its task, site, review-due date and days overdue until it
  is revised with a new entered date or withdrawn; one whose
  review is due today is named on Today that morning as review
  due today, not only once it is overdue. A signed analysis is not edited: revising it
  with a reason starts a new draft revision, the signed revision
  (steps, reviewer, signer, dates) stays in the revision history,
  and the new revision must be reviewed and signed again; a review
  or sign-off dated before the revised date is refused naming it,
  because the revision did not exist before that day. Adding a
  step after review returns the analysis to draft, because what was
  reviewed has changed. Re-adding a step already recorded, respelled
  or not, is refused naming the standing step, so one step is never
  counted twice and a reviewed analysis stays reviewed. Resubmitting a review with the recorded
  reviewer, date and notes is refused by name, so one review is
  never written into the history twice; a real re-review with a
  different reviewer, date or notes still records. A misspelled preparer or signer name is corrected
  from the analysis screen with a written reason; the status,
  revision, review, sign-off and review-due date stand and the old
  name stays named in the history. A reviewer name typed wrong is
  corrected the same way, even after sign-off, so a spelling
  mistake never forces a signed analysis back to draft. A location
  typed wrong is corrected the same way, even after sign-off, with
  the old location named in the history. A reviewer or location
  correction is dated when it happened: a correction date after
  today, or before the review (reviewer) or preparation
  (location) it corrects, is refused naming the dates, so the
  history never says a spelling was fixed before it existed. The same
  JHA ID recorded twice is refused
  naming the ID, and the identical live analysis resubmitted
  under a new ID is refused naming the analysis already
  recorded; correcting a preparer or location onto a standing
  identical analysis, or restoring a withdrawn analysis after an
  identical one was re-recorded, is refused the same way, so one
  analysis is never counted twice. A withdrawn analysis does not
  block re-recording,
  and it does not block closing its site before the prepared
  date either. Restoring an analysis prepared outside its
  site's life is refused naming the site and its opening or
  closure date, and the analysis stays withdrawn. The review and
  sign-off dates are happened moments at the site the same way:
  reviewing or signing dated after the site closed (or before it
  opened) is refused naming the site and its closure or opening
  date, closing the site before a standing review or sign-off is
  refused naming that stranded moment, and restoring a withdrawn
  analysis whose standing review or sign-off falls outside the
  site's life is refused the same way; a review or sign-off dated
  on the closure day itself still stands.
  Withdraw and restore need a reason and keep the
  history. A withdrawal is dated when it happened, never before
  the latest standing moment (preparation, review, sign-off or
  revision), and a restore never before the withdrawal it undoes;
  either date before that floor is refused naming the dates, so
  the history never says the analysis left the register before
  it stood signed, or came back before it left. Each analysis exports as CSV, one row per job step,
  carrying site, task, status, revision, reviewer, signer and
  review-due date, and a `correction_note` column naming every
  correction old -> new with its reason, so corrected names and
  locations do not read as first recorded; the same column names
  every withdraw and restore with its actor, date and reason, so a
  restored analysis does not read as never withdrawn. The **JHA board** (`/jha-board?asof=`) reads
  the same register per site at a date you enter: live analyses
  by status, overdue review past the review-due date entered for
  each analysis, due that day, the oldest overdue by name, job
  steps, and the signed share (undefined where a site has no
  live analysis); withdrawn analyses and ones prepared after
  that date are counted apart, sites with no live analysis are
  named, and the board exports as CSV with the as-of date in
  every row. The **JHA history board**
  (`/jha-history-board?asof=`) reads the same revision history
  per event type at a date you enter: events dated by then,
  analyses touched, the share of counted events (undefined
  where none), and the latest event named with its analysis,
  revision and actor; events dated after that date and undated
  legacy rows are counted apart, and the board exports as CSV
  (`/jha-history-board.csv`), one row per event type. The
  **Reviser board** (`/reviser-board?asof=YYYY-MM-DD`) reads
  the same revision history per reviser as recorded at the
  date you enter: live revisions split signed again and still
  open, the signed-again share (undefined for a reviser with
  no live revision), sites and analyses touched, the latest
  live revision, and the oldest still open one; no reviser
  quota or completion target is assumed, revisions on
  withdrawn analyses and after the date count apart, and
  board CSV (`/reviser-board.csv`) writes one row per reviser
  with the as-of date in every row and formula-leading cells
  escaped. A reviser typed respelled (case or spacing) is the
  same reviser and counts once under the first recorded
  spelling. The **Signer board**
  (`/signer-board?asof=YYYY-MM-DD`) reads the same revision
  history per signer as recorded at the date you enter: live
  signings split still current and superseded by a later
  revision, the current share (undefined for a signer with
  no live signing), sites and analyses touched, the latest
  live signing, and the oldest still current one; no signer
  quota or current-share target is assumed, signings on
  withdrawn analyses and after the date count apart, and
  board CSV (`/signer-board.csv`) writes one row per signer
  with the as-of date in every row and formula-leading cells
  escaped; a signer recorded with a respelled name (case or
  spacing) is the same signer, counted once under the first
  recorded spelling. The **Reviewer board**
  (`/reviewer-board?asof=YYYY-MM-DD`) reads the same history
  per reviewer as recorded at the date you enter: live
  reviews split signed and awaiting sign-off, the signed
  share (undefined for a reviewer with no live review),
  sites and analyses touched, the latest live review, and
  the oldest awaiting sign-off; no reviewer quota or
  signed-share target is assumed, reviews on withdrawn
  analyses and after the date count apart, and board CSV
  (`/reviewer-board.csv`) writes one row per reviewer with
  the as-of date in every row and formula-leading cells
  escaped; a reviewer recorded with a respelled name (case or
  spacing) is the same reviewer, counted once under the first
  recorded spelling. The
  **Preparer board** (`/preparer-board?asof=`) reads the same
  register per preparer as recorded at a date you enter: live
  analyses by status, overdue review past the review-due date
  entered for each analysis, due that day, the signed share
  (undefined where a preparer has no live analysis), sites and
  steps, the oldest overdue and latest live analysis by name;
  withdrawn analyses and ones prepared after that date are
  counted apart, preparers with no live analysis are named,
  and the board exports as CSV with the as-of date in every
  row. A preparer typed with different case or spacing is the
  same preparer and counts once, under the spelling first
  recorded. No review period, signed-share target, or preparer
  quota is assumed.
