# Siteward — Undo and correct, from the screen

## Undo and correct, from the screen

Everything done from the screen can be undone or corrected from the
screen, and every correction is visible in the record (Corrections
page; action history on each action). Two things are corrected by
replacement rather than reversal: a deleted photo cannot be
restored, and a closed permit is never reopened — issue a new one
referencing it.

- Import batch reversed; roster/hours rows corrected or deleted;
  worker edited or deleted, including company assignment (old → new
  company named); company corrected, engagement ended and reopened
  with reasons. A wrong `employee_id` is corrected on the
  worker's edit screen: the worker's hours rows, injury cases,
  training records and permit worker lists move
  to the new ID, a duplicate ID is refused, and the old → new ID is
  recorded under Corrections — no delete-and-reimport, no lost hours.
  A worker with injury cases — including a live case recorded
  under their full name with no employee ID, which the refusal
  names as such — training records, or named on a
  permit, cannot be deleted (the refusal names the counts,
  including how many cases are recordable), so a case never keeps
  counting in the injury rate while its worker's hours leave the
  denominator, and no history is left orphaned for a re-imported
  same ID to inherit; a clean worker delete records the name and
  the hours rows/total removed, and names any withdrawn cases.
  Renaming that worker (on the edit screen or by roster import) is
  refused by name while such a name-only case is live — link the
  case to the worker or withdraw it first — so the rename cannot
  slip the delete guard. A hire date cannot be moved after the
  worker's own hours or injury case, a site's opening date cannot
  be moved after its existing hours, inspections, observations,
  cases, or action due dates, and a site cannot be closed before
  its latest hours period, inspection, observation, or case (open
  actions are faced on the closure form itself); each refusal
  names the records it would strand.
- Incident edited (decision re-walked), withdrawn with a reason, and
  restored.
- Inspection and observation edited, withdrawn, and restored;
  observation closed on the spot and reopened; photo deleted, with
  no restore.
- Corrective action reassigned/edited, closed with evidence, reopened
  when a fix is rejected, withdrawn, and restored.
- Settings and sites corrected; an unused site deleted (a site with
  records, permits naming it, or issued reports scoped to it cannot
  be deleted — the refusal names each count); a closed site reopened with a
  reason and closed again; 300A figures corrected and
  certification cleared. Every such correction — case edit or
  re-decision, settings, site, observation closure, 300A save — lands
  on the Corrections page with old → new values, so a superseded
  300A certifier stays visible as superseded, never silently replaced.
  A parameter name in the Corrections address that the page does not
  read is refused naming the parameter, rather than ignored while
  every correction is shown as if it were the filtered list asked for.
  The corrections board reads the same register per record kind at a
  date the manager enters: corrections recorded by then, the records
  they touch, each kind's share of all corrections by then (undefined
  when nothing is counted yet) and the latest correction, with
  later and undated corrections apart; the stored log is kept
  updated during retention (1904.33,
  <https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.33>)
  and no correction quota is assumed.
- A returned inspection round recalled before rework, a rework
  withdrawn back to the previous version, spawned actions kept,
  amended, or withdrawn by choice; a manager handover recorded with
  old → new and its reason; an issued report superseded only by a
  new version with a reason, or withdrawn with its figures
  preserved as issued.
- Inspection plan occurrence cancelled, restored, marked missed, or
  moved, each with a written reason (only an open occurrence can
  change state; restore is the way back to open); training record
  withdrawn with a written reason and kept in history —
  withdrawing a renewal restores the record it superseded; open
  permit cancelled with its actual cancelled-at time and a written
  reason, the record staying in state cancelled.
