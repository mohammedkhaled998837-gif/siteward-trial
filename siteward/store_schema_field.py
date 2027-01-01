"""Field-safety schema: confined spaces, lockout, first aid, GFCI,
lifts, excavations, heat, scaffolds, weather, lone workers, fire
watches, safety walks, emergency cards, orientation, follow-ups,
inductions, fall protection, electrical work and tools.

Concatenated in store.py, in this order, as the one SCHEMA script.
"""

FIELD_SCHEMA = """CREATE TABLE IF NOT EXISTS confined_entries (
  id INTEGER PRIMARY KEY, entry_id TEXT NOT NULL UNIQUE,
  permit_pk INTEGER NOT NULL REFERENCES permits(id),
  space TEXT NOT NULL, entrants TEXT NOT NULL,
  attendant TEXT NOT NULL, entry_supervisor TEXT NOT NULL,
  entered_at TEXT NOT NULL, exited_at TEXT DEFAULT '',
  exited_by TEXT DEFAULT '', rescue TEXT NOT NULL,
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS confined_readings (
  id INTEGER PRIMARY KEY,
  entry_pk INTEGER NOT NULL REFERENCES confined_entries(id),
  substance TEXT NOT NULL, measured_value TEXT NOT NULL,
  comparison TEXT NOT NULL, limit_value TEXT NOT NULL,
  unit TEXT NOT NULL, tester TEXT NOT NULL, tested_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS loto_entries (
  id INTEGER PRIMARY KEY, lock_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  equipment TEXT NOT NULL, energy_source TEXT NOT NULL,
  isolation_point TEXT NOT NULL, device_kind TEXT NOT NULL,
  applied_by TEXT NOT NULL, applied_at TEXT NOT NULL,
  transferred_at TEXT DEFAULT '',
  work_task TEXT NOT NULL,
  released_at TEXT DEFAULT '', released_by TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS first_aid_kits (
  id INTEGER PRIMARY KEY, kit_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  location TEXT NOT NULL, contents TEXT NOT NULL,
  responsible TEXT NOT NULL, placed_date TEXT NOT NULL,
  check_interval_days INTEGER NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS first_aid_checks (
  id INTEGER PRIMARY KEY,
  kit_pk INTEGER NOT NULL REFERENCES first_aid_kits(id),
  checked_date TEXT NOT NULL, checked_by TEXT NOT NULL,
  result TEXT NOT NULL, missing_items TEXT DEFAULT '',
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS gfci_items (
  id INTEGER PRIMARY KEY, item_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  location TEXT NOT NULL, description TEXT NOT NULL,
  protection_kind TEXT NOT NULL,
  fixed_not_exposed INTEGER NOT NULL DEFAULT 0,
  competent_person TEXT NOT NULL, in_service_date TEXT NOT NULL,
  test_interval_months INTEGER NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS gfci_tests (
  id INTEGER PRIMARY KEY,
  item_pk INTEGER NOT NULL REFERENCES gfci_items(id),
  tested_date TEXT NOT NULL, tested_by TEXT NOT NULL,
  test_kind TEXT NOT NULL, trigger TEXT NOT NULL,
  result TEXT NOT NULL, defect TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS lift_plans (
  id INTEGER PRIMARY KEY, plan_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  crane TEXT NOT NULL, load_description TEXT NOT NULL,
  load_weight TEXT NOT NULL, weight_unit TEXT NOT NULL,
  weight_source TEXT NOT NULL, radius TEXT NOT NULL,
  radius_unit TEXT NOT NULL, chart_capacity TEXT NOT NULL,
  critical_threshold_percent TEXT NOT NULL,
  operator TEXT NOT NULL, planned_date TEXT NOT NULL,
  notes TEXT DEFAULT '', approved_by TEXT DEFAULT '',
  approved_date TEXT DEFAULT '', completed_date TEXT DEFAULT '',
  completed_by TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS lift_checklist_items (
  id INTEGER PRIMARY KEY,
  plan_pk INTEGER NOT NULL REFERENCES lift_plans(id),
  item_id TEXT NOT NULL, label TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  checked_by TEXT DEFAULT '', checked_date TEXT DEFAULT '',
  na_reason TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE UNIQUE INDEX IF NOT EXISTS lift_checklist_live_item
  ON lift_checklist_items(plan_pk, lower(item_id)) WHERE withdrawn=0;
CREATE TABLE IF NOT EXISTS excavations (
  id INTEGER PRIMARY KEY, excavation_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  location TEXT NOT NULL, depth_feet TEXT NOT NULL,
  protective_system TEXT NOT NULL, system_detail TEXT DEFAULT '',
  opened_date TEXT NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS excavation_inspections (
  id INTEGER PRIMARY KEY,
  excavation_pk INTEGER NOT NULL REFERENCES excavations(id),
  inspected_date TEXT NOT NULL, competent_person TEXT NOT NULL,
  result TEXT NOT NULL, findings TEXT DEFAULT '',
  precautions TEXT DEFAULT '', notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS heat_bands (
  id INTEGER PRIMARY KEY, band_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  wbgt_at_least TEXT NOT NULL, unit TEXT NOT NULL,
  work_minutes INTEGER NOT NULL, rest_minutes INTEGER NOT NULL,
  action TEXT NOT NULL,
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS heat_readings (
  id INTEGER PRIMARY KEY, reading_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  area TEXT NOT NULL, measured_at TEXT NOT NULL,
  wbgt TEXT NOT NULL, unit TEXT NOT NULL, workload TEXT NOT NULL,
  clothing_adjustment TEXT NOT NULL, measured_by TEXT NOT NULL,
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS scaffolds (
  id INTEGER PRIMARY KEY, tag_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  location TEXT NOT NULL, description TEXT DEFAULT '',
  erected_date TEXT NOT NULL, competent_person TEXT NOT NULL,
  inspection_interval_days INTEGER NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS training_requirements (
  id INTEGER PRIMARY KEY, requirement_id TEXT NOT NULL UNIQUE,
  topic TEXT NOT NULL, interval_days INTEGER NOT NULL,
  basis TEXT NOT NULL, decided_by TEXT NOT NULL,
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS weather_stops (
  id INTEGER PRIMARY KEY, stop_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  condition TEXT NOT NULL, measured_value TEXT NOT NULL,
  unit TEXT NOT NULL, threshold_value TEXT NOT NULL,
  comparison TEXT NOT NULL, threshold_basis TEXT NOT NULL,
  work_stopped TEXT NOT NULL, stopped_at TEXT NOT NULL,
  resumed_at TEXT DEFAULT '', workers_affected INTEGER NOT NULL,
  decided_by TEXT NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS scaffold_inspections (
  id INTEGER PRIMARY KEY,
  scaffold_pk INTEGER NOT NULL REFERENCES scaffolds(id),
  inspected_date TEXT NOT NULL, competent_person TEXT NOT NULL,
  result TEXT NOT NULL, findings TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS jha_history (
  id INTEGER PRIMARY KEY,
  jha_id INTEGER NOT NULL REFERENCES job_hazard_analyses(id),
  revision INTEGER NOT NULL, event TEXT NOT NULL,
  actor TEXT DEFAULT '', event_date TEXT DEFAULT '',
  detail TEXT DEFAULT '');

CREATE TABLE IF NOT EXISTS lone_worker_shifts (
  id INTEGER PRIMARY KEY,
  worker_id INTEGER NOT NULL REFERENCES workers(id),
  site_id INTEGER NOT NULL REFERENCES sites(id),
  work_date TEXT NOT NULL, start_time TEXT NOT NULL,
  end_time TEXT NOT NULL, interval_minutes INTEGER NOT NULL,
  contact_name TEXT NOT NULL, location TEXT NOT NULL,
  task TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  returned_at TEXT DEFAULT '',
  close_reason TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '',
  created_date TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fire_watches (
  id INTEGER PRIMARY KEY,
  permit_pk INTEGER NOT NULL REFERENCES permits(id),
  watcher TEXT NOT NULL, work_ended_at TEXT NOT NULL,
  watch_minutes INTEGER NOT NULL,
  completed_at TEXT DEFAULT '', completed_by TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS fire_watch_checks (
  id INTEGER PRIMARY KEY,
  fire_watch_id INTEGER NOT NULL REFERENCES fire_watches(id),
  checked_at TEXT NOT NULL, checked_by TEXT NOT NULL,
  result TEXT NOT NULL, note TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS lone_worker_checkins (
  id INTEGER PRIMARY KEY,
  shift_id INTEGER NOT NULL REFERENCES lone_worker_shifts(id),
  checked_at TEXT NOT NULL, method TEXT NOT NULL,
  taken_by TEXT NOT NULL, note TEXT DEFAULT '',
  UNIQUE(shift_id, checked_at));
CREATE TABLE IF NOT EXISTS safety_walks (
  id INTEGER PRIMARY KEY, walk_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  walk_date TEXT NOT NULL, walked_by TEXT NOT NULL,
  area TEXT NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS safety_findings (
  id INTEGER PRIMARY KEY, finding_id TEXT NOT NULL UNIQUE,
  walk_id INTEGER NOT NULL REFERENCES safety_walks(id),
  location TEXT NOT NULL, description TEXT NOT NULL,
  priority TEXT NOT NULL, owner TEXT NOT NULL,
  action_agreed TEXT NOT NULL, due_date TEXT NOT NULL,
  closed_by TEXT DEFAULT '', closed_date TEXT DEFAULT '',
  evidence TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS emergency_cards (
  id INTEGER PRIMARY KEY, card_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  assembly_point TEXT NOT NULL, reporting_means TEXT NOT NULL,
  verified_date TEXT NOT NULL, verified_by TEXT NOT NULL,
  review_interval_days INTEGER NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS emergency_contacts (
  id INTEGER PRIMARY KEY, contact_id TEXT NOT NULL UNIQUE,
  card_id INTEGER NOT NULL REFERENCES emergency_cards(id),
  person_name TEXT NOT NULL, role TEXT NOT NULL,
  phone TEXT NOT NULL, duty_note TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS sub_orientation_sessions (
  id INTEGER PRIMARY KEY, session_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  company_name TEXT NOT NULL, session_date TEXT NOT NULL,
  presenter TEXT NOT NULL, topics TEXT NOT NULL,
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS sub_orientation_attendees (
  id INTEGER PRIMARY KEY, attendee_id TEXT NOT NULL UNIQUE,
  session_id INTEGER NOT NULL REFERENCES sub_orientation_sessions(id),
  person_name TEXT NOT NULL, trade TEXT NOT NULL,
  acknowledgement TEXT NOT NULL,
  ack_date TEXT DEFAULT '', ack_method TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS incident_followups (
  id INTEGER PRIMARY KEY, followup_id TEXT NOT NULL UNIQUE,
  incident_id INTEGER NOT NULL REFERENCES incidents(id),
  item TEXT NOT NULL, owner TEXT NOT NULL, due_date TEXT NOT NULL,
  status TEXT NOT NULL, done_date TEXT DEFAULT '',
  done_by TEXT DEFAULT '', evidence_note TEXT DEFAULT '',
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS heat_plan_checks (
  id INTEGER PRIMARY KEY, check_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  check_date TEXT NOT NULL, shift TEXT NOT NULL,
  checked_by TEXT NOT NULL, water_status TEXT NOT NULL,
  shade_status TEXT NOT NULL, rest_status TEXT NOT NULL,
  emergency_status TEXT NOT NULL,
  corrective_action TEXT DEFAULT '', notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS visitor_inductions (
  id INTEGER PRIMARY KEY, induction_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  visitor_name TEXT NOT NULL, organisation TEXT NOT NULL,
  host_name TEXT NOT NULL, inductor TEXT NOT NULL,
  induction_date TEXT NOT NULL, topics TEXT NOT NULL,
  escort TEXT NOT NULL, acknowledgement TEXT NOT NULL,
  ack_date TEXT DEFAULT '', ack_method TEXT DEFAULT '',
  validity_days INTEGER NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS fall_areas (
  id INTEGER PRIMARY KEY, area_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  location TEXT NOT NULL, protection_system TEXT NOT NULL,
  competent_person TEXT NOT NULL,
  check_interval_days INTEGER NOT NULL, opened_date TEXT NOT NULL,
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS fall_area_checks (
  id INTEGER PRIMARY KEY, check_id TEXT NOT NULL UNIQUE,
  area_pk INTEGER NOT NULL REFERENCES fall_areas(id),
  checked_date TEXT NOT NULL, checked_by TEXT NOT NULL,
  result TEXT NOT NULL, findings TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS electrical_installations (
  id INTEGER PRIMARY KEY, installation_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  kind TEXT NOT NULL, location TEXT NOT NULL,
  interval_days INTEGER NOT NULL, interval_basis TEXT NOT NULL,
  decided_by TEXT NOT NULL, in_service_date TEXT NOT NULL,
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS electrical_inspections (
  id INTEGER PRIMARY KEY, inspection_id TEXT NOT NULL UNIQUE,
  installation_id INTEGER NOT NULL
    REFERENCES electrical_installations(id),
  inspected_date TEXT NOT NULL, inspector TEXT NOT NULL,
  result TEXT NOT NULL, defect TEXT DEFAULT '',
  notes TEXT DEFAULT '', correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS tools (
  id INTEGER PRIMARY KEY, tool_id TEXT NOT NULL UNIQUE,
  site_id INTEGER NOT NULL REFERENCES sites(id),
  kind TEXT NOT NULL, name TEXT NOT NULL, serial TEXT NOT NULL,
  location TEXT NOT NULL, interval_days INTEGER NOT NULL,
  interval_basis TEXT NOT NULL, decided_by TEXT NOT NULL,
  in_service_date TEXT NOT NULL, notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS tool_inspections (
  id INTEGER PRIMARY KEY, inspection_id TEXT NOT NULL UNIQUE,
  tool_pk INTEGER NOT NULL REFERENCES tools(id),
  inspected_date TEXT NOT NULL, inspector TEXT NOT NULL,
  result TEXT NOT NULL, guard_state TEXT NOT NULL,
  defect TEXT DEFAULT '', notes TEXT DEFAULT '',
  correction_note TEXT DEFAULT '',
  withdrawn INTEGER NOT NULL DEFAULT 0, withdraw_reason TEXT DEFAULT '');
"""
