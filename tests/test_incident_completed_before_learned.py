"""A 301 cannot be completed before the case was learned of.

Hand numbers: incident 2027-03-10, learned 2027-03-15, completed
2027-03-12 is 3 days before learned, so it is refused naming both
dates with nothing saved. Completed on the learned day itself
(2027-03-15) or the day after (2027-03-16) saves. Correcting the
learned date past a standing completed date is refused the same way.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentCompletedBeforeLearned(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CoCompletedLearned",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MgrCompletedLearned",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="SiteCompletedLearned"))
        self.base = {
            "employee_name": "WorkerCompletedLearned",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-15",
            "description": "fall completed before learned",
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
        found = conn.execute(
            "SELECT learned_date, completed_date FROM incidents ORDER BY id"
        ).fetchall()
        conn.close()
        return found

    def test_completed_before_learned_refused_naming_both(self):
        s, _h, b = self.c.post(
            "/incidents/new", dict(self.base, completed_date="2027-03-12")
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        self.assertIn("2027-03-12", b)
        self.assertIn("2027-03-15", b)
        self.assertEqual(self.rows(), [])

    def test_completed_on_or_after_learned_saves(self):
        for completed in ("2027-03-15", "2027-03-16"):
            with self.subTest(completed=completed):
                s, _h, b = self.c.post(
                    "/incidents/new",
                    dict(
                        self.base,
                        completed_date=completed,
                        description=f"fall completed {completed}",
                    ),
                )
                self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(
            self.rows(),
            [("2027-03-15", "2027-03-15"), ("2027-03-15", "2027-03-16")],
        )

    def test_correcting_learned_past_completed_refused(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                learned_date="2027-03-11",
                completed_date="2027-03-12",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        s, _h, b = self.c.post(
            "/incidents/1/edit",
            dict(
                self.base,
                learned_date="2027-03-14",
                completed_date="2027-03-12",
            ),
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        self.assertIn("2027-03-12", b)
        self.assertIn("2027-03-14", b)
        self.assertEqual(self.rows(), [("2027-03-11", "2027-03-12")])


if __name__ == "__main__":
    unittest.main()
