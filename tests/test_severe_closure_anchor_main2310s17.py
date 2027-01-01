"""Closure severe-event owner runs from the death, not the learning.

Hand numbers: incident 2027-03-01, learned 2027-03-02, death
2027-03-20 is 19 days after the incident (inside the 30-day
1904.39 fatality window), recordable G. The 8-hour duty runs from
finding out about the fatality, so closing 2027-03-20 or 2027-03-21
with no reporting owner is refused naming the death date, even
though closure is 18/19 days after learned_date and past the
7-day entry window (2027-03-02 + 7 = 2027-03-09). Naming the owner
stands. Controls: death 2027-03-05 with closure 2027-03-20 stands
with no owner (window long past); an inpatient case learned
2027-03-02 closing 2027-03-03 with no owner is still refused.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class SevereClosureAnchor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 21)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CoAnchor2310",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MgrAnchor2310",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="SiteAnchor2310"))
        self.base = {
            "employee_name": "WorkerAnchor2310",
            "site_id": "1",
            "incident_date": "2027-03-01",
            "learned_date": "2027-03-02",
            "description": "fall severe anchor",
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
            "case_type": "injury",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, **over):
        s, _h, b = self.c.post("/incidents/new", dict(self.base, **over))
        self.assertTrue(str(s).startswith("303"), (s, b))
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id, recordable, outcome FROM incidents ORDER BY id DESC"
        ).fetchone()
        conn.close()
        return row

    def close(self, closed_date, **over):
        fields = {"closed_date": closed_date, "closure_reason": "done2310s17"}
        fields.update(over)
        return self.c.post("/sites/1/close", fields)

    def closed_date(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT closed_date FROM sites WHERE id=1").fetchone()
        conn.close()
        return row[0]

    def test_late_death_closure_without_owner_refused(self):
        row = self.add(death="1", date_of_death="2027-03-20")
        self.assertEqual(row[1:], (1, "G"))
        for closed in ("2027-03-20", "2027-03-21"):
            s, _h, b = self.close(closed)
            self.assertTrue(str(s).startswith("200"), (s, b))
            self.assertIn("Nothing was saved", b)
            self.assertIn("1904.39", b)
            self.assertIn("2027-03-20", b)
            self.assertEqual(self.closed_date(), "")
        s, _h, b = self.close(
            "2027-03-21", **{f"entry_owner_{row[0]}": "OwnerAnchor2310"}
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.closed_date(), "2027-03-21")

    def test_early_death_closure_after_window_stands(self):
        self.add(death="1", date_of_death="2027-03-05")
        s, _h, b = self.close("2027-03-20")
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.closed_date(), "2027-03-20")

    def test_inpatient_learned_anchor_unchanged(self):
        self.add(inpatient="1", medical_beyond_first_aid="1")
        s, _h, b = self.close("2027-03-03")
        self.assertTrue(str(s).startswith("200"), (s, b))
        self.assertIn("1904.39", b)
        self.assertEqual(self.closed_date(), "")


if __name__ == "__main__":
    unittest.main()
