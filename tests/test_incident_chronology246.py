"""Breaker 237: incident chronology must be guarded on the screen.

Learned/death/completed dates before the incident, a death with no
date, hire/DOB after the incident, absurd day counts and garbage
times were all stored (303). Each must be refused by name with
nothing saved; a coherent case still saves, and correcting the
refused entry on the edit screen works.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentChronology246(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co246",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr246",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site246"))
        self.base = {
            "employee_name": "Worker246",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall246",
            "new_case": "1",
            "work_related": "1",
            "days_away": "3",
            "restriction_days": "0",
            "case_type": "injury",
            "medical_beyond_first_aid": "1",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def count(self):
        conn = sqlite3.connect(self.db)
        n = conn.execute("SELECT count(*) FROM incidents").fetchone()[0]
        conn.close()
        return n

    def test_coherent_case_saves(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                incident_time="09:40",
                hire_date="2027-01-02",
                date_of_birth="1990-05-01",
                completed_date="2027-03-12",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.count(), 1)

    def test_each_chronology_attack_refused_named_nothing_saved(self):
        attacks = [
            ({"learned_date": "2027-03-01"}, "2027-03-01"),
            ({"death": "1", "date_of_death": "2027-03-01"}, "2027-03-01"),
            ({"death": "1", "date_of_death": ""}, "date of death"),
            ({"date_of_death": "2027-03-12"}, "death"),
            ({"completed_date": "2027-01-01"}, "2027-01-01"),
            ({"hire_date": "2027-06-01"}, "2027-06-01"),
            ({"date_of_birth": "2028-01-01"}, "2028-01-01"),
            ({"days_away": "999999"}, "999999"),
            ({"restriction_days": "999999"}, "999999"),
            ({"incident_time": "99:99"}, "99:99"),
            ({"time_began_work": "25:61"}, "25:61"),
            ({"learned_date": "2027-02-30"}, "2027-02-30"),
        ]
        for extra, needle in attacks:
            with self.subTest(extra=extra):
                s, _h, b = self.c.post("/incidents/new", dict(self.base, **extra))
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn(needle.lower(), b.lower())
                self.assertEqual(self.count(), 0)

    def test_all_errors_named_at_once(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                learned_date="2027-03-01",
                hire_date="2027-06-01",
                incident_time="99:99",
            ),
        )
        self.assertTrue(str(s).startswith("200"), s)
        for needle in ("2027-03-01", "2027-06-01", "99:99"):
            self.assertIn(needle, b)
        self.assertEqual(self.count(), 0)

    def test_edit_to_incoherent_refused_and_correction_works(self):
        s, _h, b = self.c.post("/incidents/new", dict(self.base))
        self.assertTrue(str(s).startswith("303"), (s, b))
        s, _h, b = self.c.post(
            "/incidents/1/edit", dict(self.base, learned_date="2027-03-01")
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        conn = sqlite3.connect(self.db)
        learned = conn.execute(
            "SELECT learned_date FROM incidents WHERE id=1"
        ).fetchone()[0]
        conn.close()
        self.assertEqual(learned, "2027-03-11")
        s, _h, b = self.c.post(
            "/incidents/1/edit", dict(self.base, learned_date="2027-03-12")
        )
        self.assertTrue(str(s).startswith("303"), (s, b))


if __name__ == "__main__":
    unittest.main()
