# Siteward — Undo and correct, from the screen

## Undo and correct, from the screen

Everything done from the screen can be undone or corrected from the
screen, and every correction is visible in the record (Corrections
page; action history on each action). A hazard or near-miss report
correction that changes nothing is refused by name and writes no
history line, so resubmitting the form does not inflate the record.
Correcting a converted report's reported date past its corrective
action's due date is refused by name, so the action never falls due
before the report that raised it. Restoring a withdrawn action
beside an identical open one (same title, site, owner and due date)
is refused naming that action, as creating or editing into it is,
unless the manager ticks that it is genuinely separate work and
writes why on the restore form.
The same refusal covers a corrective-action correction sent back
with the values it already stands at, and a site edit resubmitted
with every recorded value. Two things are corrected by
replacement rather than reversal: a deleted photo cannot be
restored, and a closed permit is never reopened — issue a new one
referencing it.

- Import batch reversed (reversing a roster batch is refused by
  name, changing nothing, while later records name a worker it
  added — hours, injury cases, training, permits, PPE issues,
  toolbox attendance, equipment assignments or lone-worker
  shifts — so the reversal cannot orphan those registers or crash
  on a lone shift, the same guard as deleting the worker);
  roster/hours rows corrected or deleted
  (correcting an hours row to the value it already stands at is
  refused by name, so a resubmitted form writes no false edit);
  worker edited or deleted, including company assignment (old → new
  company named; an edit sent back with every recorded value is
  refused by name and writes no audit line); company corrected,
  engagement ended and reopened with reasons. A wrong
  `employee_id` is corrected on the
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
  worker's own hours, injury case, standing PPE issue, equipment
  assignment, standing lone shift, toolbox talk attended or
  standing permit naming them (on the
  edit screen or by roster re-import; a training certificate from
  before this hire does not block it), a site's opening date cannot
  be moved after its existing hours, inspections, observations,
  cases, or action due dates, and a site cannot be closed before
  its latest hours period, inspection, observation, or case (open
  actions are faced on the closure form itself); each refusal
  names the records it would strand.
- Incident edited (decision re-walked), withdrawn with a reason, and
  restored; an incident edit submitted with every recorded value
  unchanged is refused by name and writes no history. A withdrawn
  incident is not edited until it is restored; the refusal names
  the withdrawal reason, and every withdraw and restore stays
  named with its date and reason in the case screen's history, so
  a restored case does not read as never withdrawn. A hazard
  report withdrawn and restored keeps both events, with the withdrawal reason, in the history on
  its page and in the CSV.
- Inspection and observation edited, withdrawn, and restored, each
  restore with a written reason naming the withdrawal it undoes;
  observation closed on the spot and reopened with a written reason
  naming the closure; photo deleted, with
  no restore. An edit submitted with the values already recorded is
  refused by name and writes no audit line, so resubmitting the form
  does not inflate the record. A withdrawn observation is not
  edited until it is restored; the refusal names the first
  withdrawal reason. Withdrawing and restoring an inspection or
  an observation stays named, with the withdrawal reason and the
  date, in the history on the inspection page after the restore.
  The same observation resubmitted respelled, corrected into a
  standing one, or restored beside an identical re-recording is
  refused naming the standing observation; a withdrawn
  observation does not block re-recording it once. Restoring a
  withdrawn observation observed after its site closed is refused
  naming the site and closure date, and it stays withdrawn.
  Withdrawing an
  observation with a live corrective action linked to it is
  refused naming the observation and the action, so the work
  never answers a withdrawn source; withdraw that action on its
  screen first, and the observation withdrawal then stands.
- Corrective action reassigned/edited, closed with evidence, reopened
  when a fix is rejected, withdrawn, and restored.
  A closed action's verifier name and evidence note are each
  corrected on its screen with a reason, old wording named in the
  history, so a typo never forces a reopen that would clear the
  closure date and evidence. A withdrawn
  action is not edited until it is restored; the refusal names the
  withdrawal reason. A withdrawn toolbox talk is likewise not
  corrected until it is restored; the refusal names the withdrawal
  reason, and its withdraw and restore reasons stay named on the
  talk page and in the attendance CSV after it is restored.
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
  amended, or withdrawn by choice (an amend obeys the action
  guards: no cleared field filled back in, a real due date inside
  the site's life and not before the observation that spawned it,
  and no identical open action); a manager
  handover recorded with
  old → new and its reason; an issued report superseded only by a
  new version with a reason, or withdrawn with its figures
  preserved as issued.
- Inspection plan occurrence cancelled, restored, marked missed, or
  moved, each with a written reason (only an open occurrence can
  change state; restore is the way back to open, and every event
  with its reason stays named on the plan screen after a restore);
  training record
  withdrawn with a written reason and kept in history —
  withdrawing a renewal restores the record it superseded; open
  permit cancelled with its actual cancelled-at time and a written
  reason, the record staying in state cancelled.
