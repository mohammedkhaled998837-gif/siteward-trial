"""Day-run stops and defects: each test fails before its fix.

S1 Today overdue table Source column empty for an action created
   from an observation.
S2 Certifier phone missing from the face of the 300A summary.
S3 Form 301 generated for non-recordable cases, unmarked.
Plus: dirty-hours "-696 hours" wording, sutures citation
1904.7(b)(5)(ii)(D), empty day_to_day_supervised accepted,
ITA 300A header ein_number instead of official template ein.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import forms as formlib
from siteward import importing, ita_templates, rules
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DayRunFixTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 29)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def test_s1_today_overdue_table_shows_action_source(self):
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO observations(site_id, observed_date, description) "
            "VALUES(1, '2026-02-10', 'Guardrail section missing')"
        )
        conn.commit()
        conn.close()
        self.c.post(
            "/actions/new",
            {
                "title": "Reinstall guardrail section",
                "site_id": "1",
                "owner": "Omar Hassan",
                "due_date": "2026-12-28",
                "observation_id": "1",
            },
        )
        _s, _h, body = self.c.request("GET", "/")
        overdue = body.split("Overdue corrective actions")[1]
        overdue = overdue.split("Due today and this week")[0]
        self.assertIn("Reinstall guardrail section", overdue)
        self.assertIn("Observation #1", overdue)

    def test_s2_certifier_phone_on_300a_face(self):
        self.c.post(
            "/forms/300a?site=1&year=2026",
            {
                "annual_average_employees": "24",
                "total_hours_worked": "46088",
                "certified_by": "Layla Mansour",
                "certified_title": "Operations Director",
                "certified_phone": "512-555-0142",
                "certified_date": "2026-12-29",
            },
        )
        _s, _h, body = self.c.request("GET", "/forms/300a?site=1&year=2026")
        face = body.split("Employment information and certification")[0]
        self.assertIn("Layla Mansour", face)
        self.assertIn("512-555-0142", face)

    def _incident(self, name, **extra):
        fields = {
            "employee_name": name,
            "site_id": "1",
            "incident_date": "2026-01-14",
            "location": "Level 3",
            "description": "Cut finger, bandage only",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
        }
        fields.update(extra)
        return self.c.post("/incidents/new", fields)

    def test_s3_no_301_for_non_recordable_case(self):
        self._incident("Sara Nasser")
        _s, _h, body = self.c.request("GET", "/incidents/1/301")
        self.assertIn("not recordable", body.lower())
        self.assertIn("no OSHA Form 301", body)
        self.assertNotIn("OSHA Form 301 — Injury and Illness", body)
        _s, _h, case = self.c.request("GET", "/incidents/1")
        self.assertNotIn("Printable 301 incident report", case)

    def test_s3_recordable_case_still_gets_301(self):
        self._incident("Omar Hassan", days_away="5")
        _s, _h, body = self.c.request("GET", "/incidents/1/301")
        self.assertIn("OSHA Form 301 — Injury and Illness", body)
        self.assertIn("2026-01", body)

    def test_dirty_hours_no_negative_period_bound(self):
        text = (
            "employee_id,site,period_start,period_end,hours_worked\n"
            "E001,Riverside Tower,2026-03-01,2026-02-01,160\n"
        )
        _rows, errors, _d = importing.parse_hours(
            text,
            site_names={"Riverside Tower"},
            employee_ids={"E001"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        joined = " ".join(errors)
        self.assertIn("period_end 2026-02-01 is before period_start", joined)
        self.assertNotIn("more than the -", joined)
        self.assertNotIn("hours in the period", joined)

    def test_hours_over_valid_period_still_rejected(self):
        text = (
            "employee_id,site,period_start,period_end,hours_worked\n"
            "E001,Riverside Tower,2026-02-01,2026-02-02,160\n"
        )
        _rows, errors, _d = importing.parse_hours(
            text,
            site_names={"Riverside Tower"},
            employee_ids={"E001"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        self.assertIn("more than the 48 hours in the period", " ".join(errors))

    def test_empty_day_to_day_supervised_is_line_error(self):
        with open(
            "fixtures/import-bugs/roster-empty-cells.csv", encoding="utf-8"
        ) as fh:
            text = fh.read()
        rows, errors, _d = importing.parse_roster(
            text, site_names={"Riverside Tower", "North Depot"}, slash_format="DMY"
        )
        joined = "\n".join(errors)
        self.assertIn("Line 6: day_to_day_supervised is missing", joined)
        self.assertEqual([r["employee_id"] for r in rows], ["E216"])

    def test_medical_treatment_cites_sutures_subparagraph(self):
        decision = rules.decide(
            new_case=True, work_related=True, medical_beyond_first_aid=True
        )
        self.assertTrue(decision.recordable)
        joined = " ".join(decision.reasons)
        self.assertIn("1904.7(b)(5)(ii)(D)", joined)
        self.assertIn("sutures", joined.lower())

    def test_ita_300a_header_matches_official_template(self):
        self.assertEqual(ita_templates.check_300a_header(formlib.ITA_300A_COLUMNS), [])
        self.assertEqual(formlib.ITA_300A_COLUMNS[1], "ein")


if __name__ == "__main__":
    unittest.main()
