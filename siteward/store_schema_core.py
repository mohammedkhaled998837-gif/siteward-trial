"""Core records schema: settings, sites, companies, workers, hours,
inspections, observations, photos, actions, hazards, incidents,
summaries, imports, audit, manager tenure and issued reports.

Concatenated in store.py, in this order, as the one SCHEMA script.
"""

CORE_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sites (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
  street_address TEXT DEFAULT '', city TEXT DEFAULT '', state TEXT DEFAULT '',
  zip TEXT DEFAULT '', naics_code TEXT DEFAULT '',
  industry_description TEXT DEFAULT '', ein_number TEXT DEFAULT '',
  size_code TEXT DEFAULT '', establishment_type TEXT DEFAULT '',
  is_establishment INTEGER NOT NULL DEFAULT 1,
  opened_date TEXT DEFAULT '', expected_duration TEXT DEFAULT '',
  log_arrangement TEXT DEFAULT '', shared_log_with TEXT DEFAULT '',
  closed_date TEXT DEFAULT '', closure_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS companies (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL, contact TEXT DEFAULT '', scope TEXT DEFAULT '',
  ended_date TEXT DEFAULT '', ended_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS workers (
  id INTEGER PRIMARY KEY, employee_id TEXT NOT NULL UNIQUE,
  full_name TEXT NOT NULL, job_title TEXT DEFAULT '',
  site_id INTEGER REFERENCES sites(id), hire_date TEXT DEFAULT '',
  employment_type TEXT DEFAULT '', date_of_birth TEXT DEFAULT '',
  sex TEXT DEFAULT '', address TEXT DEFAULT '',
  day_to_day_supervised TEXT DEFAULT '',
  company_id INTEGER REFERENCES companies(id));
CREATE TABLE IF NOT EXISTS hours_entries (
  id INTEGER PRIMARY KEY, employee_id TEXT DEFAULT '',
  site_id INTEGER NOT NULL REFERENCES sites(id),
  period_start TEXT NOT NULL, period_end TEXT NOT NULL, hours TEXT NOT NULL,
  UNIQUE(employee_id, site_id, period_start, period_end));
CREATE TABLE IF NOT EXISTS inspections (
  id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id),
  inspection_date TEXT NOT NULL, inspector TEXT NOT NULL,
  area TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'planned',
  notes TEXT DEFAULT '', withdrawn INTEGER NOT NULL DEFAULT 0,
  round_id INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 1,
  review_status TEXT NOT NULL DEFAULT '', submitted_by TEXT DEFAULT '',
  submitted_date TEXT DEFAULT '', return_reason TEXT DEFAULT '',
  returned_by TEXT DEFAULT '', returned_date TEXT DEFAULT '',
  rework_started INTEGER NOT NULL DEFAULT 0,
  snapshot TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS observations (
  id INTEGER PRIMARY KEY, inspection_id INTEGER REFERENCES inspections(id),
  site_id INTEGER NOT NULL REFERENCES sites(id),
  observed_date TEXT NOT NULL, observer TEXT DEFAULT '',
  location TEXT DEFAULT '', severity TEXT DEFAULT '',
  description TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
  closure_note TEXT DEFAULT '', withdrawn INTEGER NOT NULL DEFAULT 0,
  origin_observation_id INTEGER);
CREATE TABLE IF NOT EXISTS photos (
  id INTEGER PRIMARY KEY, observation_id INTEGER REFERENCES observations(id),
  action_id INTEGER, kind TEXT NOT NULL DEFAULT 'photo',
  filename TEXT NOT NULL, content_type TEXT NOT NULL, data BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS actions (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT DEFAULT '',
  site_id INTEGER NOT NULL REFERENCES sites(id), owner TEXT NOT NULL,
  due_date TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
  observation_id INTEGER REFERENCES observations(id),
  incident_id INTEGER, hazard_report_id INTEGER,
  committee_decision_id INTEGER, drill_finding_id INTEGER,
  exposure_sample_id INTEGER,
  created_date TEXT NOT NULL,
  closed_date TEXT DEFAULT '', evidence_note TEXT DEFAULT '',
  verified_by TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS hazard_reports (
  id INTEGER PRIMARY KEY, report_id TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL, site_id INTEGER NOT NULL REFERENCES sites(id),
  reported_date TEXT NOT NULL, reporter TEXT DEFAULT '',
  location TEXT NOT NULL, description TEXT NOT NULL,
  immediate_action TEXT DEFAULT '',
  action_id INTEGER REFERENCES actions(id),
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS action_history (
  id INTEGER PRIMARY KEY, action_id INTEGER NOT NULL REFERENCES actions(id),
  event_date TEXT NOT NULL, event TEXT NOT NULL, detail TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS incidents (
  id INTEGER PRIMARY KEY, case_number TEXT DEFAULT '',
  worker_employee_id TEXT DEFAULT '', employee_name TEXT NOT NULL,
  job_title TEXT DEFAULT '', site_id INTEGER NOT NULL REFERENCES sites(id),
  incident_date TEXT NOT NULL, incident_time TEXT DEFAULT '',
  learned_date TEXT DEFAULT '', location TEXT DEFAULT '',
  description TEXT NOT NULL, body_part TEXT DEFAULT '',
  object_substance TEXT DEFAULT '', case_type TEXT NOT NULL DEFAULT 'injury',
  privacy_case INTEGER NOT NULL DEFAULT 0,
  decided INTEGER NOT NULL DEFAULT 1,
  new_case INTEGER, work_related INTEGER, work_related_exception TEXT DEFAULT '',
  death INTEGER NOT NULL DEFAULT 0, days_away INTEGER NOT NULL DEFAULT 0,
  restricted INTEGER NOT NULL DEFAULT 0, restriction_days INTEGER NOT NULL DEFAULT 0,
  medical_beyond_first_aid INTEGER NOT NULL DEFAULT 0,
  loss_of_consciousness INTEGER NOT NULL DEFAULT 0,
  significant_diagnosed INTEGER NOT NULL DEFAULT 0,
  special_criterion TEXT DEFAULT '',
  recordable INTEGER, outcome TEXT DEFAULT '', decision_reasons TEXT DEFAULT '',
  date_of_birth TEXT DEFAULT '', hire_date TEXT DEFAULT '', sex TEXT DEFAULT '',
  employee_address TEXT DEFAULT '', physician TEXT DEFAULT '',
  treatment_facility TEXT DEFAULT '', treated_in_er INTEGER NOT NULL DEFAULT 0,
  inpatient INTEGER NOT NULL DEFAULT 0, time_began_work TEXT DEFAULT '',
  nar_before TEXT DEFAULT '', nar_what_happened TEXT DEFAULT '',
  nar_injury TEXT DEFAULT '', date_of_death TEXT DEFAULT '',
  completed_by TEXT DEFAULT '', completed_title TEXT DEFAULT '',
  completed_phone TEXT DEFAULT '', completed_date TEXT DEFAULT '',
  amputation INTEGER NOT NULL DEFAULT 0,
  loss_of_eye INTEGER NOT NULL DEFAULT 0,
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS annual_summaries (
  id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id),
  year INTEGER NOT NULL, annual_average_employees TEXT DEFAULT '',
  total_hours_worked TEXT DEFAULT '', certified_by TEXT DEFAULT '',
  certified_title TEXT DEFAULT '', certified_phone TEXT DEFAULT '',
  certified_date TEXT DEFAULT '', certified_snapshot TEXT DEFAULT '',
  change_reason TEXT DEFAULT '', UNIQUE(site_id, year));
CREATE TABLE IF NOT EXISTS pending_imports (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, filename TEXT DEFAULT '',
  content TEXT NOT NULL, created_date TEXT NOT NULL,
  content_hash TEXT DEFAULT '', delimiter TEXT DEFAULT ',');
CREATE TABLE IF NOT EXISTS applied_files (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, filename TEXT DEFAULT '',
  content_hash TEXT NOT NULL, applied_date TEXT NOT NULL,
  rows_imported INTEGER NOT NULL, reversal TEXT DEFAULT '',
  reversed_date TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS used_submissions (
  token TEXT PRIMARY KEY, submitted_date TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY, entity TEXT NOT NULL, entity_id TEXT DEFAULT '',
  event TEXT NOT NULL, detail TEXT DEFAULT '', event_date TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS manager_tenure (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL,
  effective_from TEXT NOT NULL, effective_to TEXT DEFAULT '',
  reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS issued_reports (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL,
  period_start TEXT NOT NULL, period_end TEXT NOT NULL,
  issued_by TEXT NOT NULL, issued_date TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1, supersedes_id INTEGER,
  reason TEXT DEFAULT '', withdrawn INTEGER NOT NULL DEFAULT 0,
  withdraw_reason TEXT DEFAULT '', payload TEXT NOT NULL,
  payload_hash TEXT DEFAULT '', scope TEXT DEFAULT '');
"""
