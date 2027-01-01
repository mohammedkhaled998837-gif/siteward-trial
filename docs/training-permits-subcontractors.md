# Training, hazardous-work permits, subcontractors — sources

Verified 2026-12-29 against OSHA regulation text (osha.gov mirrors of
29 CFR 1910/1926). This extends the "United States — OSHA" named country
setting; another country's rules are another setting with own sources.
Sample files: `fixtures/training-permits/README.md`.
Nothing below invents a period OSHA does not state: where a standard
sets no calendar expiry, the program says so and any review date is the
safety manager's own, labelled owner decision.

## 1. Training records and expiry alerts

### 1.1 What each standard actually requires

| topic | who / trainer | record OSHA requires | calendar period | retraining trigger | source |
| --- | --- | --- | --- | --- | --- |
| General instruction | each employee, employer instructs | none prescribed | none | — | 1926.21(b)(2) https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21 |
| Fall protection | each employee who might be exposed; competent person | **written certification record**: name/identity, date(s), signature of trainer or employer; latest kept | **none** | workplace/equipment change makes training obsolete, or inadequacy shown | 1926.503 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.503 |
| Scaffolds | users by qualified person; erectors/inspectors by competent person | none prescribed | none | worksite/equipment change, proficiency not retained | 1926.454 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.454 |
| Ladders/stairways | users, competent person | none prescribed | none | as necessary | 1926.1060 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1060 |
| Confined spaces (construction) | each affected employee, language/vocabulary understood, before first assignment | **training records**: employee name, trainer names, dates; available while employed | **none** | duty change, new hazard, deviation/inadequacy | 1926.1207 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1207 |
| Crane operator | trained, certified/licensed, evaluated before operating | accredited certification or government licence; employer evaluation record at site | **5 years** accredited (d)(4) and audited-employer (e)(6)(ii); licence period stipulated, max 5 years (c)(1)(v) | performance/evaluation indicates retraining | 1926.1427 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1427 |
| Signal person | qualified evaluator (third-party or employer) | **documentation at site** while employed, specifying signal types | none stated | actions show requirements not met → no signalling until retrained + reassessed | 1926.1428 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1428 |
| Qualified rigger | employer determines qualification for the specific lift; no third-party evaluator or card required by the standard | none prescribed (evidence may support employer determination) | none | per-lift determination | 1926.1401/1425; OSHA interpretation 2014-03-18 https://www.osha.gov/laws-regs/standardinterpretations/2014-03-18 |
| Forklift / powered industrial truck | formal + practical + workplace evaluation | **certification**: operator name, training date, evaluation date, trainer/evaluator identity | **evaluation at least every 3 years** (l)(4)(iii) | unsafe operation, accident/near-miss, new truck/conditions | 1910.178(l) via 1926.602(d) https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.178 |
| Respirator | training before use; fit test tight-fitting facepiece | program records per 1910.134 | **fit test at least annually** (f)(2); **retraining annually** (k)(5) | new facepiece, physical change, workplace change, inadequacy | 1910.134 via 1926.103 https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.134 |
| Hazard communication | employees exposed to hazardous chemicals | none prescribed | none (new-hazard training when hazards change) | new chemical/hazard | 1926.59 / 1910.1200 https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.1200 |
| First aid | person(s) with valid first-aid certificate available where no infirmary/clinic/hospital in near proximity | certificate | card's own expiry (issuer), not an OSHA period in 1926.50 | card expiry | 1926.50 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.50 |

UNVERIFIED / not claimed: OSHA 10/30 outreach cards are not an OSHA
expiry requirement in the sections above; if the manager tracks them,
the period is an owner/client rule recorded by name. State Plan
variations not sourced per state.

### 1.2 Records and alerts

- `training_record`: worker, topic, standard citation chosen from the
  table above (or free topic labelled owner rule), training date(s),
  trainer/evaluator name, evidence note/photo, **expiry_kind** one of
  `osha_calendar` (period computed from the cited section, shown with
  its link), `card_expiry` (date printed on the card, entered),
  `owner_review` (manager's date, labelled owner decision),
  `trigger` (no date; retraining events recorded against it).
  The form refuses `osha_calendar` for topics whose section sets no
  period (fixture `training-dirty.csv` line 6) — that false precision
  is exactly how a manager gets misled.
- Alerts on Today: expired, expiring within the manager-chosen horizon
  (setting asked at setup, nothing preselected), trigger-due
  (change/inadequacy/deviation recorded, retraining not yet recorded).
  Each alert names worker, company, topic, date/trigger, and source.
  Hand count: fixtures README (1 expired, 3 expiring, 2 trigger,
  4 current of 10).
- Recording a retraining supersedes the old record; the old stays
  visible. Correcting a date/trainer is an audited correction;
  withdrawing a record entered in error keeps it in history with
  reason. Import follows the six-bug rules (encoding choice, duplicate
  record_id rejected, empty required cell = line error, all errors at
  once, 0 imported said plainly, delimiter shown). A record identical
  to a standing one under a new record_id is refused naming the
  standing record, so one training is never counted twice; a withdrawn
  record does not block recording it again. Correcting a trainer name
  is refused the same way when it would make the record identical to
  another standing one. A mistyped training date is correctable on the
  same form, still not after its expiry/review or trigger date and not
  after the worker's company ended; a record in a retraining chain is
  withdrawn and re-recorded instead, so the chain is rebuilt.
- Permit issue checks the named workers' relevant records and refuses
  or warns by name (expired crane certificate on a lift is a refusal,
  fixture `permits-dirty.csv` line 7; trigger-due fall protection on
  hot work at height is a named warning the issuer must acknowledge —
  owner policy, recorded). A permit starting before a named
  worker's hire date is refused naming the worker and hire date on
  both the screen and the CSV import; starting on the hire date
  itself stands.

## 2. Hazardous-work permits

General lifecycle for every type: **draft → issued (authorizer named,
validity start/end entered by issuer) → open → closed / cancelled /
terminated / expired-unclosed (flagged, never auto-closed)**.
Confined-space completion is the exception that proves the mapping:
1926.1205(e)(1) has the entry supervisor *cancel* the permit when
operations complete, and 1926.1205(f) retention (at least 1 year)
covers cancelled permits — so a confined-space permit that ends
normally is stored as **cancelled_retained**, never plain closed,
and the retention/annual-review list is built from that state.
Cancelled-before-entry confined permits are cancelled_retained too,
with the reason distinguishing them. A draft permit that will not
be issued is cancelled from the permits screen with its reason
(confined-space drafts retained the same way); a draft cannot be
closed, because it was never issued.
Suspension/resumption are events on the open permit. Reopening a
closed permit is refused; a new permit references the old. Correcting
an issued permit creates a new version beside the original with
reason; cancelling requires reason; every transition is audited with
who/when. The actual close/cancel time is a recorded date: past
the future-date horizon you chose in Settings (if any) it is
refused by name as a likely wrong year (a
far-future close time would otherwise pass the hot-work fire-watch
check trivially), and nothing is saved. Permit numbers are unique; the same permit submitted twice
is rejected with its number. No validity period is preselected:
the issuer enters end time, bounded only where a standard bounds it (confined
space below). A company max-validity policy is a named
owner setting (fixture: one shift).

### 2.1 Hot work — 1926.352 (construction) + 1910.252(a) (general industry)

- Construction: move object or movable fire hazards, confine heat/
  sparks/slag, no welding where flammable paints/compounds/dust create
  a hazard, extinguishing equipment immediately available, additional
  personnel guard against fire during work and **for a sufficient
  period after** where normal precautions are not sufficient, same
  precautions on the opposite side of walls/floors/ceilings.
  https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352
- General industry adds the numbers construction leaves open:
  combustibles closer than **35 feet** trigger fire watch; fire watch
  maintained **at least a half hour after** completion; area inspected
  by the individual authorizing the work, authorization **preferably
  in the form of a written permit**; management designates the
  authorizer and advises contractors of flammable materials/hazards.
  https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.252
- Design: permit records location, work, authorizer, fire-watch name,
  35-ft combustible check (moved/shielded/opposite-side watch),
  extinguisher check, prohibited-area check. Closure requires the
  fire-watch end time (work end + manager's adopted period; fixture
  adopts the 1910.252 half hour as a named owner setting for
  construction) — closing earlier is refused (dirty fixture line 5).

### 2.2 Confined space — 1926 Subpart AA (construction), not 1910.146

Construction entry is governed by 1926.1203–1213; 1910.146 is general
industry and must not be cited as the construction rule.
- Host employer / controlling contractor / entry employer duties and
  information exchange: 1926.1203
  https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1203
- Permit program, attendant outside for the duration, coordination
  when several employers work in/near the space, concluding entry:
  1926.1204 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1204
- Permitting process: entry supervisor signs before entry, permit
  available to entrants, **duration may not exceed the time required
  to complete the assigned task**, termination duties, cancelled
  permits retained **at least 1 year**: 1926.1205
  https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1205
- Permit contents: date + authorized duration, entrants by name/
  roster, atmospheric-hazard detection if ventilation stops,
  attendant by name, entry supervisor by name + signature, isolation/
  control measures, test results with tester names and times, rescue
  services + summoning means, communication procedures, equipment,
  other safety information, additional permits (e.g. hot work):
  1926.1206 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206
- Import dates: slash dates are read only in the format recorded in
  settings (fixture: month-first `MM/DD/YYYY`, chosen by the owner in
  `settings.csv`); ISO is always accepted and a date that does not
  fit the chosen format is an error by line, never reinterpreted.
  A whitespace-only cell counts as empty on import and is named as
  such; the clean fixture carries truly empty cells.
- Training alerts count each record once, in precedence order:
  expired, then trigger-due, then expiring within the horizon, then
  current — a record both trigger-due and expiring is counted as
  trigger-due and named with both facts. Respirator annual
  retraining (1910.134(k)(5)) is its own training record type,
  separate from the annual fit test record.
- Design: the permit form is exactly the 1926.1206 list; empty
  attendant/supervisor/rescue/test fields refuse issue with each
  missing item named (dirty fixture line 4). Termination (atmosphere,
  prohibited condition, attendant cannot perform duties) is a state
  with reason, distinct from normal closure. Cancelled/terminated
  permits are retained and listed for the annual program review
  (1926.1204(n) via 1205(f)).

### 2.3 Electrical / lockout

- Construction electrical safety is 1926 Subpart K; locking/tagging of
  circuits 1926.417, and only qualified persons work on/near exposed
  energized parts (1926.405(a)(2) qualified-person rule).
  https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.417
- 1910.147 lockout/tagout **does not cover construction**
  (1910.147(a)(1)(ii)(A)); where general-industry servicing is in
  scope, outside personnel and the on-site employer must inform each
  other of their procedures (1910.147(f)(2)), training certification
  contains name + date (c)(7)(iv), periodic inspection at least
  annually (c)(6). The program labels which regime the manager
  selected; it never silently applies 1910.147 to construction.
  https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.147
- Design: isolation permit records equipment/circuit, isolation
  points, lock/tag numbers, who applied each lock, verification of
  de-energized state and by whom, affected workers notified.
  Closure requires each lock removed by the person who applied it
  (or the recorded exceptional-removal procedure with reason);
  shift handover transfers locks by name, never by deleting the
  permit. Energized-work justification, if the manager allows it at
  all, is an owner policy field — no OSHA construction permit form
  is claimed.

### 2.4 Lifting — 1926 Subpart CC + rigging 1926.251 / 1910.184

- Operator trained/certified/evaluated (1926.1427, §1.1), signal
  person qualified + documented (1926.1428), qualified rigger
  determined by employer for the lift (1926.1425(c) during assembly/
  disassembly; general rigging duties Subpart CC).
- Rigging equipment inspected before use each shift; slings inspected
  each day before use by a competent person designated by the
  employer; damaged slings removed immediately; alloy chain slings
  thorough periodic inspection at intervals no greater than 12 months.
  1926.251 https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.251
  (1910.184(d) is the general-industry sling rule — same daily
  competent-person inspection; label the regime.)
- Design: lift permit/plan records crane + configuration, load +
  radius as entered (no capacity calculation is claimed — the load
  chart is the manufacturer's, attached as evidence), operator +
  certificate expiry checked at issue, signal person + documentation,
  qualified rigger named with basis, sling inspection by named
  competent person that day, ground/power-line checks as entered
  facts, suspension events (wind etc. with the manager's entered
  limit — no wind limit is invented). "Critical lift" is an owner/
  client designation recorded by name, not an OSHA term claimed here.

## 3. Subcontractors without double-counting

- `company`: own or subcontractor, contact; worker belongs to one
  payroll company at a time (transfer recorded with date; history
  kept). Hours import carries company; unknown company = line error.
- Case attribution has three labelled fields: **payroll employer**,
  **recording employer** (who supervises day-to-day, 1904.31 — cases
  of workers not on the payroll but supervised day-to-day are recorded
  by the supervisor; coordinate so each case is recorded once), and
  **site**. https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.31
- Rate views, each labelled with numerator and denominator:
  company view (payroll cases ÷ that company's hours), log view
  (recording-employer cases ÷ hours the manager assigns to that log,
  shown explicitly), site view (all cases once ÷ all hours once).
  The site total never sums company views that overlap; fixture
  proves 2 cases in both views, never 3, TRIR 55.56 site vs 62.50
  own / 83.33 SteelFix / 0.00 VoltEdge.
- Subcontractor onboarding: company record with scope, named competent
  persons, training records for its workers (§1), permits issued to
  it (§2), hours + cases monthly. Removing a company with records is
  refused; ending its engagement is a dated state, records retained,
  and the end date cannot fall inside a standing hours period of
  its workers (the period end binds, as at hours import).
  Correcting a worker's company re-attributes future hours only;
  past hours/cases move only by audited correction naming the effect
  on already-issued reports (superseded version, never silent).
- Multi-employer coordination facts the standards require are
  recorded, not assumed: confined-space host/controlling/entry
  information exchange (1926.1203), hot-work contractor advice on
  flammables (1910.252(a)(2)(xiii)(D)), lockout procedure exchange
  where 1910.147 applies (f)(2).

## 4. Owner monthly report inputs

The monthly owner report is assembled only from records above, each
figure traceable to its list: hours by company + site total; cases
by classification with payroll/recording attribution; TRIR/DART with
labelled numerator per company and site; inspections/observations
and overdue actions by company; permits issued/closed/cancelled/
terminated/expired-unclosed by type and company (expired-unclosed
named, never hidden); training expired/expiring/trigger-due by
company; subcontractors on site with worker counts. Issued report is
frozen under the issuing manager's name; correction = new version
beside the old with diff. No figure
is typed into the report by hand.

