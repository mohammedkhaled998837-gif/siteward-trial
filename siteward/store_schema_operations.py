"""Operations schema: training, permits, plans, toolbox talks,
chemicals, equipment, job hazard analyses, committee, drills,
exposures, visitors and PPE.

Concatenated in store.py, in this order, as the one SCHEMA script.
"""

OPERATIONS_SCHEMA = """CREATE TABLE IF NOT EXISTS training_records (
  id INTEGER PRIMARY KEY, record_id TEXT NOT NULL UNIQUE,
  worker_id TEXT NOT NULL, topic TEXT DEFAULT '',
  standard TEXT DEFAULT '', training_date TEXT NOT NULL,
  trainer_or_evaluator TEXT DEFAULT '', expiry_kind TEXT NOT NULL,
  expiry_or_review_date TEXT DEFAULT '', trigger_event TEXT DEFAULT '',
  trigger_date TEXT DEFAULT '', evidence TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '',
  superseded_by TEXT DEFAULT '', correction_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS permits (
  id INTEGER PRIMARY KEY, permit_id TEXT NOT NULL UNIQUE,
  type TEXT NOT NULL, site TEXT DEFAULT '', location TEXT DEFAULT '',
  company_id TEXT DEFAULT '', issued_by TEXT DEFAULT '',
  starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'open', workers TEXT DEFAULT '',
  controls TEXT DEFAULT '', work_ended_at TEXT DEFAULT '',
  closed_at TEXT DEFAULT '', close_note TEXT DEFAULT '',
  correction_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS permit_events (
  id INTEGER PRIMARY KEY, permit_id INTEGER NOT NULL REFERENCES permits(id),
  event TEXT NOT NULL, actor TEXT DEFAULT '', at TEXT DEFAULT '',
  note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS spawned_action_decisions (
  id INTEGER PRIMARY KEY, inspection_id INTEGER NOT NULL,
  action_id INTEGER NOT NULL, choice TEXT NOT NULL,
  detail TEXT DEFAULT '', decided_date TEXT NOT NULL,
  UNIQUE(inspection_id, action_id));
CREATE TABLE IF NOT EXISTS plan_items (
  id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id),
  area TEXT NOT NULL, title TEXT NOT NULL, item_type TEXT NOT NULL,
  basis TEXT NOT NULL, frequency_kind TEXT NOT NULL, weekday TEXT DEFAULT '',
  interval_days TEXT DEFAULT '', anchor_date TEXT DEFAULT '',
  shifts_per_day INTEGER NOT NULL DEFAULT 1, calendar TEXT NOT NULL,
  owner TEXT NOT NULL, competence_recorded TEXT NOT NULL,
  active_from TEXT NOT NULL, active_to TEXT NOT NULL,
  plan_version INTEGER NOT NULL DEFAULT 1, shift_duty_cover TEXT DEFAULT '',
  ended_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS toolbox_talks (
  id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id),
  talk_date TEXT NOT NULL, topic TEXT NOT NULL,
  presenter TEXT NOT NULL, notes TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '',
  created_date TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS toolbox_attendance (
  id INTEGER PRIMARY KEY,
  talk_id INTEGER NOT NULL REFERENCES toolbox_talks(id),
  employee_id TEXT NOT NULL, full_name TEXT NOT NULL,
  present INTEGER NOT NULL DEFAULT 0,
  UNIQUE(talk_id, employee_id));
CREATE TABLE IF NOT EXISTS chemicals (
  id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id),
  product_identifier TEXT NOT NULL, manufacturer TEXT DEFAULT '',
  hazard_wording TEXT DEFAULT '', work_area TEXT NOT NULL,
  quantity TEXT DEFAULT '', unit TEXT DEFAULT '',
  sds_revision_date TEXT DEFAULT '', sds_accessible_at TEXT DEFAULT '',
  sds_filename TEXT DEFAULT '', sds_content_type TEXT DEFAULT '',
  sds_data BLOB, container_expiry_date TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'present',
  removed_date TEXT DEFAULT '', removed_reason TEXT DEFAULT '',
  correction_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS plan_occurrences (
  id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES plan_items(id),
  due_date TEXT NOT NULL, display_due TEXT DEFAULT '', shift TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open', completed_date TEXT DEFAULT '',
  completed_by TEXT DEFAULT '', equipment_decision TEXT DEFAULT '',
  cancel_reason TEXT DEFAULT '', trigger TEXT DEFAULT '',
  inspection_id INTEGER, move_reason TEXT DEFAULT '',
  UNIQUE(item_id, due_date, shift, trigger));

CREATE TABLE IF NOT EXISTS equipment_items (
  id INTEGER PRIMARY KEY, item_id TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL, description TEXT DEFAULT '',
  site TEXT NOT NULL, basis TEXT NOT NULL,
  interval_days TEXT DEFAULT '', retired_reason TEXT DEFAULT '',
  correction_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS equipment_inspections (
  id INTEGER PRIMARY KEY,
  item_id INTEGER NOT NULL REFERENCES equipment_items(id),
  inspection_date TEXT NOT NULL, inspector TEXT NOT NULL,
  result TEXT NOT NULL, notes TEXT DEFAULT '',
  void_reason TEXT DEFAULT '', correction_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS equipment_assignments (
  id INTEGER PRIMARY KEY,
  item_id INTEGER NOT NULL REFERENCES equipment_items(id),
  employee_id TEXT NOT NULL, assigned_date TEXT NOT NULL,
  returned_date TEXT DEFAULT '', return_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS job_hazard_analyses (
  id INTEGER PRIMARY KEY, jha_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  task TEXT NOT NULL, location TEXT DEFAULT '',
  prepared_by TEXT NOT NULL, prepared_date TEXT NOT NULL,
  review_due_date TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft', prev_status TEXT DEFAULT '',
  revision INTEGER NOT NULL DEFAULT 1,
  reviewer TEXT DEFAULT '', review_date TEXT DEFAULT '',
  review_notes TEXT DEFAULT '',
  signer TEXT DEFAULT '', sign_date TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS jha_steps (
  id INTEGER PRIMARY KEY,
  jha_id INTEGER NOT NULL REFERENCES job_hazard_analyses(id),
  step_no INTEGER NOT NULL, step TEXT NOT NULL, hazard TEXT NOT NULL,
  control_kind TEXT NOT NULL, controls TEXT NOT NULL,
  responsible TEXT DEFAULT '', UNIQUE(jha_id, step_no));
CREATE TABLE IF NOT EXISTS committee_meetings (
  id INTEGER PRIMARY KEY, meeting_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  meeting_date TEXT NOT NULL, chair TEXT NOT NULL,
  cadence_days INTEGER NOT NULL, notes TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS committee_attendees (
  id INTEGER PRIMARY KEY,
  meeting_id INTEGER NOT NULL REFERENCES committee_meetings(id),
  name TEXT NOT NULL, role TEXT DEFAULT '',
  present INTEGER NOT NULL, UNIQUE(meeting_id, name));
CREATE TABLE IF NOT EXISTS committee_decisions (
  id INTEGER PRIMARY KEY,
  meeting_id INTEGER NOT NULL REFERENCES committee_meetings(id),
  decision TEXT NOT NULL, owner TEXT NOT NULL, due_date TEXT NOT NULL,
  action_id INTEGER REFERENCES actions(id));
CREATE TABLE IF NOT EXISTS emergency_drills (
  id INTEGER PRIMARY KEY, drill_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  drill_date TEXT NOT NULL, kind TEXT NOT NULL,
  conducted_by TEXT NOT NULL, scenario TEXT NOT NULL,
  assembly_point TEXT NOT NULL,
  evacuation_seconds INTEGER NOT NULL,
  expected_headcount INTEGER NOT NULL,
  accounted_headcount INTEGER NOT NULL,
  cadence_days INTEGER NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS drill_findings (
  id INTEGER PRIMARY KEY,
  drill_id INTEGER NOT NULL REFERENCES emergency_drills(id),
  finding TEXT NOT NULL, owner TEXT NOT NULL, due_date TEXT NOT NULL,
  action_id INTEGER REFERENCES actions(id));
CREATE TABLE IF NOT EXISTS drill_muster (
  id INTEGER PRIMARY KEY,
  drill_id INTEGER NOT NULL REFERENCES emergency_drills(id),
  person_name TEXT NOT NULL, muster_point TEXT NOT NULL,
  status TEXT NOT NULL, counted_by TEXT NOT NULL,
  counted_at TEXT NOT NULL, history TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS exposure_samples (
  id INTEGER PRIMARY KEY, sample_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  agent TEXT NOT NULL, task_area TEXT NOT NULL,
  sampled_date TEXT NOT NULL, sampled_by TEXT NOT NULL,
  worker_or_area TEXT NOT NULL, measured_value TEXT NOT NULL,
  unit TEXT NOT NULL, limit_value TEXT NOT NULL,
  limit_basis TEXT NOT NULL, averaging_period TEXT NOT NULL,
  notes TEXT DEFAULT '',
  action_id INTEGER REFERENCES actions(id),
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS exposure_history (
  id INTEGER PRIMARY KEY,
  sample_pk INTEGER NOT NULL REFERENCES exposure_samples(id),
  event_date TEXT NOT NULL, event TEXT NOT NULL, detail TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS visitor_entries (
  id INTEGER PRIMARY KEY, entry_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  person_name TEXT NOT NULL, kind TEXT NOT NULL,
  company TEXT NOT NULL, host TEXT NOT NULL, purpose TEXT NOT NULL,
  entry_at TEXT NOT NULL, expected_departure TEXT NOT NULL,
  departed_at TEXT DEFAULT '', departed_by TEXT DEFAULT '',
  induction_by TEXT NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS ppe_issues (
  id INTEGER PRIMARY KEY, issue_id TEXT NOT NULL UNIQUE,
  employee_id TEXT NOT NULL, item TEXT NOT NULL,
  specification TEXT DEFAULT '', issued_date TEXT NOT NULL,
  issued_by TEXT NOT NULL,
  replacement_interval_days INTEGER NOT NULL, notes TEXT DEFAULT '',
  replaced_by_id INTEGER REFERENCES ppe_issues(id),
  replaced_date TEXT DEFAULT '', replaced_reason TEXT DEFAULT '',
  returned_date TEXT DEFAULT '', return_reason TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
"""
