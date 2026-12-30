# Siteward — Training and hazardous permits

## Training and hazardous permits

This page explains how training records and permits for
hazardous work are entered, imported, and kept current.

- **Training** (`/training`): import `training.csv` (encoding chosen
  explicitly — a typed encoding the form never offered, or one
  carrying a control character, is refused naming the typed value
  or the character code, with 0 imported, on the permits import
  too; duplicate record IDs rejected naming the ID, and a
  case, invisible-format, extra-whitespace or NFC/NFD variant
  of a recorded ID is the same
  record, refused naming the recorded spelling; every
  error at once with its line, including an empty topic, standard,
  trainer/evaluator or evidence cell, which is never filled in;
  a dirty file says **0 imported**). Kind and dates must agree: an
  `osha_calendar`, `card_expiry` or `owner_review` record needs its
  expiry/review date (empty would read current forever), a `trigger`
  record carries no expiry date, a trigger event and its date go
  together and cannot predate the training, a training date more
  than ten years ahead is refused as a likely wrong year, an
  expiry/review date more than 3660 days after the training date is
  refused by line as a likely wrong year — it would read current for
  decades and never alert; that bound is a typo guard, not an OSHA
  validity period — and
  evidence over 10,000 characters is refused naming its length.
  A control character (NUL, escape, …) in the record ID, topic,
  standard, trainer/evaluator, trigger event or evidence is
  refused by line naming the field and character code, with
  nothing imported from that row; tab stays allowed, and a
  newline inside the trigger event or evidence stays allowed.
  Topic and standard identity ignores case, invisible format
  characters and extra whitespace, so a renewal so spelled still supersedes.
  Alerts as of a chosen date: expired, expiring within your chosen
  alert horizon (Settings — no default is assumed; until you choose,
  the screen asks), trigger-due, current. A typed as-of date that is
  not a valid YYYY-MM-DD date is refused by name on the training and
  permits screens, with no counts shown for it; no as-of date means
  today, while a present blank as-of date is refused naming the
  blank field and a control character in it is refused naming its
  code — today is never substituted for a typed blank. A parameter
  name in the training or permits address that the page does not
  read, such as a mistyped as-of name, is refused naming the
  parameter with no counts shown, never ignored while today's
  counts stand in for the chosen date's. "Expiring" includes the
  chosen date itself and everything up to and
  including the horizon end date (chosen date + horizon days);
  expiring the day after the horizon end is current, and expiring
  before the chosen date is expired. A calendar expiry is only
  claimed where the cited standard sets a period: crane operator
  certification 5 years (1926.1427,
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1427>),
  forklift evaluation every 3 years (1910.178(l) via 1926.602(d),
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.178> and
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.602>),
  respirator fit test and retraining annually (1910.134 via
  1926.103,
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.134>).
  Fall protection (1926.503), scaffold (1926.454), confined space
  (1926.1207) and signal person (1926.1428) are trigger-retraining
  duties with no calendar period in the cited section — claiming an
  OSHA expiry for them is refused at import; an owner review date is
  labelled as the employer's, never as an OSHA expiry. Recording a
  retraining for the same worker, topic and standard supersedes the
  old record: the old row stays visible marked "superseded by" the
  new record and no longer counts in the alerts, so a renewal clears
  the expired alert (sources: `docs/training-permits-
  subcontractors.md`). Withdrawing the renewal from the screen
  restores the record it superseded. Withdrawing a record needs a
  written reason and keeps it in history; withdrawing it again is
  refused naming the first reason. A withdraw reason over 10,000
  characters is refused by name and nothing is saved. A control
  character (NUL, BEL, ESC, DEL, …) in a training-record or injury-
  case withdraw reason is likewise refused by name, naming the
  field and the character code, and nothing is saved; tab is
  whitespace and allowed, and newline stays allowed in the reason.
- **Toolbox talks** (`/toolbox`): record a short safety briefing at a
  site — date, topic, presenter, notes, and who attended. Choose the
  site and date and the screen lists the expected roster (workers
  assigned to that site, hired on or before the date, and not with a
  company whose engagement ended before it); tick who attended and
  everyone else expected is recorded as missing, frozen as of that
  day, with present/missing counts and the attendance percentage.
  The same topic at the same site on the same date is refused as
  already recorded, an attendee who is not on the expected roster
  is refused by name, and a blank topic, presenter or date is
  refused naming each empty field — nothing is filled in. A talk
  can be corrected (topic, presenter, notes, attendance) with a
  written reason, withdrawn with a reason, and restored — unless
  the same talk was recorded again while it was withdrawn, in
  which case restoring is refused naming the recorded talk, so
  the talk and its attendance are never counted twice; the
  attendance sheet downloads as CSV with present/missing per
  worker. The program prescribes no frequency, duration or topic —
  those are the manager's choices; the instruction duty behind the
  record is 29 CFR 1926.21(b)(2) (the employer shall instruct each
  employee in the recognition and avoidance of unsafe conditions),
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21>.
  The **Toolbox board** (`/toolbox-board?asof=YYYY-MM-DD&cadence_days=`)
  reads the same register per site at a date and a cadence in days
  the manager enters: live talks, the latest talk and topic, days
  since it, the next due date and whether it is overdue, due today,
  or in date, and attendance present/expected/missing with the
  attendance share (undefined where nobody was expected or no date
  has been entered yet); a site with no live talk by then is named,
  withdrawn talks are counted apart, and talks dated after the
  entered date enter no count. Board CSV
  (`/toolbox-board.csv?asof=YYYY-MM-DD&cadence_days=`) writes one
  row per site, with the as-of date and cadence in every row.
  The **Presenter board** (`/presenter-board?asof=YYYY-MM-DD`)
  reads the same register per presenter at a date the manager
  enters: live talks, attendance present/expected with the
  share (undefined where nobody was expected), sites covered,
  and the latest live talk; withdrawn and after-date talks are
  counted apart, a presenter with no live talk by then is
  named, and board CSV (`/presenter-board.csv?asof=YYYY-MM-DD`)
  writes one row per presenter with the as-of date in every row.
  The **Topic board** (`/topic-board?asof=YYYY-MM-DD`) reads
  the same register per topic as recorded at a date the manager
  enters: live talks, attendance present/expected with the
  share (undefined where nobody was expected), sites and
  presenters covered, and the latest live talk; withdrawn and
  after-date talks are counted apart, a topic with no live talk
  by then is named, no topic quota or attendance-share target
  is assumed, and board CSV (`/topic-board.csv?asof=YYYY-MM-DD`)
  writes one row per topic with the as-of date in every row.
  The **Attendance board** (`/attendance-board?asof=YYYY-MM-DD`)
  reads the same register per worker at a date the manager
  enters: live talks each worker was expected at, present and
  absent as recorded with the share (undefined where a worker
  was expected at none), sites covered, and the latest live
  expected talk; withdrawn and after-date talks are counted
  apart, a worker expected at no live talk by then is named,
  and board CSV (`/attendance-board.csv?asof=YYYY-MM-DD`)
  writes one row per worker with the as-of date in every row.
- **Permits** (`/permits`): hot work, confined space, electrical and
  lifting permits, imported or issued on screen; the issuer enters
  the end time — no validity is preselected. The electrical permit is an employer permit:
  construction electrical duties sit in 1926.417 (locking/tagging
  circuits, <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.417>)
  and 1926.405(a)(2) (qualified persons,
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.405>),
  and no OSHA validity period is claimed for the permit itself. Expired-unclosed
  permits are flagged by name and never auto-closed. The
  **Permit board** (`/permit-board`) groups the same register
  for the day — active today, expired-unclosed, not yet
  started and finished — by the window the issuer entered on
  each permit, naming the days left, the days past the entered
  end, or the days until it starts; it claims no validity
  period of its own, and closing or cancelling on the permits
  screen moves the board. The board exports as CSV
  (`/permit-board.csv`), one row per permit with its board
  state. The **Permit events board**
  (`/permit-events-board?asof=`) reads the finish events
  recorded when a permit is closed or cancelled, per event
  type at a date you enter: events dated by then, permits
  touched, the share of counted events (undefined where
  none), and the latest event named with its permit and
  entered time; events dated after that date and undated
  legacy rows are counted apart, and the board exports as
  CSV (`/permit-events-board.csv`), one row per event type.
  Completing a
  confined-space permit records it as cancelled and retained for at
  least 1 year (1926.1205(e)(1)/(f),
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1205>),
  with the retain-until date shown; a confined permit naming no
  attendant is refused: an attendant must be stationed outside
  (1926.1204(f),
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1204>)
  and identified on the permit (1926.1206(f),
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206>). Hot work cannot close before
  the fire watch ends: construction 1926.352 requires a fire watch
  for a sufficient period
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352>);
  how many minutes is your adopted setting in Settings (the
  general-industry 30 minutes in 1910.252 is not preselected), and
  closure asks until you choose. A work_ended_at past your chosen
  future-date horizon is refused by name at issue (a wrong-year
  typo guard you set, not an OSHA deadline), because stored it
  would make that
  fire-watch closure check impossible to satisfy. An open lifting permit whose
  operator's crane certificate expired before the lift date is
  refused naming the expiry; only the operator certificate record
  itself (1926.1427) counts; rigging/sling inspection duties are
  cited at 1926.251
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.251>), so another crane topic or an owner
  review date neither covers an expired certificate nor refuses a
  lift under a current one. Closing needs the actual closed-at
  time and a written reason; a closed permit is never reopened —
  issue a new one referencing it. Any open permit can instead be
  cancelled from the screen with its actual cancelled-at time and a
  written reason; the record stays, in state cancelled (confined
  space: cancelled and retained as above), and the entered
  closed_at is shown on the permits list and in Corrections. A
  close or cancel reason over 10000 characters is refused naming
  its length and the limit, and nothing is saved; a reason at the
  limit records whole. A control character in the close or cancel
  reason is likewise refused naming the field and the character
  code; tab and newline in the reason are ordinary text.
  Issuing or importing a permit with an empty site, location,
  company, issued-by, workers or controls cell is refused naming
  every empty field, and nothing is stored. Permit text over the
  program's limits (permit ID, location and issued-by 300
  characters; workers, controls and close note 10000) is likewise
  refused naming the field, its length and the limit, on issue and
  on import alike. A control character (such as NUL, BEL or ESC)
  in the permit ID, location, issued-by, workers, controls or
  close note is likewise refused naming the field and the
  character code, on issue and on import alike; tab, and newline
  in the long-text fields, are ordinary text. On issue the typed
  value is checked as written, so a whitespace control character
  at either end is refused by name too, never trimmed away in
  silence. A permit ID that is a
  case, invisible-format/extra-whitespace or NFC/NFD variant of a recorded one is the same
  permit, refused naming the recorded spelling. The site, company
  and every worker named must already exist — create the site,
  company and roster first; identity variants resolve to the stored
  spelling and ghosts are refused by name, all at once. A permit
  starting after its company's engagement ended is refused naming
  the company and both dates, on import and from the screen; one
  that started before the engagement ended can still be recorded.
  Permit
  times are site-local wall times: a date-time carrying a timezone
  offset is refused by name, never guessed. State and closed_at
  must agree on import (a closed permit needs its closed_at, an
  unfinished one must not carry one), and no permit closes before
  it starts, on import or from the screen; cancelling before the
  start stays legitimate. A closed_at past your chosen
  future-date horizon is refused by line on import, as on the
  screen close; this is a typo guard you set, not an OSHA
  deadline. A start more than ten years ahead, or a
  window longer than ten years, is refused by name as a likely
  wrong year — it would read valid for decades and never flag
  expired-unclosed; this is a typo guard, not an OSHA validity
  period. Full sources:
  `docs/training-permits-subcontractors.md`; sample fixture:
  `fixtures/training-permits/` (10 training records, 9 permits).
