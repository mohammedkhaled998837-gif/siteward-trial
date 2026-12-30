# Siteward — Lone and remote worker check-ins

## Lone and remote worker check-ins

This page explains how Siteward schedules lone and remote
workers and tracks their expected check-ins.

- **Lone worker check-ins** (`/lone-workers`): schedule a worker
  alone or remote — worker, site, date, start and end, location,
  task, the named contact who receives check-ins, and the check-in
  interval in minutes **you enter**; nothing is preselected.
  Expected check-ins fall due one interval after the start and
  every interval after that, up to and including the end time. A
  slot is met by a check-in recorded after the previous due time
  and on or before this one; a check-in after a due time does not
  erase that slot, it can meet the next one. Enter an as-of moment
  and the screen lists met, **missed** (worker, location, due
  time, contact) and not-yet-due check-ins; slots after a recorded
  safe return are not expected. Record each check-in with its time,
  method and who took it, record the safe return, and withdraw or
  restore a shift with a reason, all from the screen. The same
  worker, date and start scheduled twice, and the same check-in
  moment recorded twice, are refused by name; restoring a
  withdrawn shift over a live one for the same worker, date and
  start is refused the same way. Export
  (`/lone-workers.csv?as_of=...`) writes one row per expected slot
  with its status as of the moment you enter. The source is
  guidance, labelled as such: HSE lone-working guidance says to
  monitor lone workers and keep in touch, with pre-agreed
  intervals of regular contact and a reliable system to confirm
  the worker has returned to base
  (<https://www.hse.gov.uk/lone-working/employer/training-supervision-monitoring.htm>).
  It is not a US federal rule and it sets no interval, so the
  program invents none and no grace period: the interval, contact
  and what happens on a missed check-in are yours to agree.
- **Lone worker board** (`/lone-board`): every lone shift in one
  state at the moment you enter — ended, not returned first, then
  on shift with a missed check-in, on shift, not yet started, and
  returned safe — with a per-site summary, met and missed slots,
  the met share (undefined until a slot is due), and the contact
  to chase; withdrawn shifts are counted apart. Export
  (`/lone-board.csv?as_of=...`) writes one row per shift with the
  as-of moment in every row. Same HSE guidance source as above; it
  sets no interval and no grace period, so the board invents
  neither and assumes no clock.
- **Receiver board** (`/receiver-board?as_of=YYYY-MM-DDTHH:MM`)
  reads the same check-in records per receiver as recorded at
  the moment you enter: live check-ins split taken as the
  shift's named contact and taken for another contact, the
  share of all live check-ins (undefined with no live
  check-in), workers, sites, shifts and methods, and the
  latest live check-in; check-ins after the moment and on
  withdrawn shifts are counted apart, and the board CSV
  (`/receiver-board.csv?as_of=YYYY-MM-DDTHH:MM`) writes one
  row per receiver with the moment in every row and
  formula-leading cells escaped. Same HSE guidance source as
  above; it sets no interval, so the board assumes no
  receiver quota or share target.
