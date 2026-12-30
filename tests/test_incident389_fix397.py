"""Breaker 389 defect 4: incident form had no text caps and stored a
ghost worker_employee_id.

Description 100000 and employee_name/location 5000 were stored (303);
worker_employee_id=GHOST389 (no such worker) was accepted and stored.
Each must be refused by name with nothing saved, all errors at once;
boundary values and a real worker (including a case/zero-width
variant of the stored id, breaker310 identity) still save, and a
typed name with no worker chosen still saves.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class Incident389Fix397(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co397",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr397",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site397"))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id) "
            "VALUES('W397', 'Worker397', 1)"
        )
        conn.commit()
        conn.close()
        self.base = {
            "employee_name": "Worker397",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall397",
            "new_case": "1",
            "work_related": "1",
            "days_away": "3",
            "restriction_days": "0",
            "case_type": "injury",
            "medical_beyond_first_aid": "1",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        out = [dict(r) for r in conn.execute("SELECT * FROM incidents")]
        conn.close()
        return out

    def test_ghost_worker_refused_named_nothing_saved(self):
        s, _h, b = self.c.post(
            "/incidents/new", dict(self.base, worker_employee_id="GHOST397")
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        self.assertIn("GHOST397", b)
        self.assertIn("does not exist", b)
        self.assertEqual(self.rows(), [])

    def test_huge_texts_refused_named_all_at_once(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                employee_name="N" * 5000,
                location="L" * 5000,
                description="D" * 100000,
                nar_what_happened="W" * 10001,
            ),
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        for needle in ("5000", "100000", "10001", "300", "10000"):
            self.assertIn(needle, b)
        self.assertEqual(self.rows(), [])

    def test_boundary_values_and_typed_name_save(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                employee_name="N" * 300,
                location="L" * 300,
                description="D" * 10000,
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["employee_name"], "N" * 300)
        self.assertEqual(rows[0]["description"], "D" * 10000)
        self.assertEqual(rows[0]["worker_employee_id"], "")

    def test_real_worker_and_variant_resolve_to_stored_id(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(self.base, employee_name="", worker_employee_id="w\u200b397"),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["worker_employee_id"], "W397")
        self.assertEqual(rows[0]["employee_name"], "Worker397")


if __name__ == "__main__":
    unittest.main()
