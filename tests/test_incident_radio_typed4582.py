"""A mistyped incident radio answer is refused, not a 500.

Posting ``new_case=yes`` (the form only offers 1/0) used to crash
re-rendering the form: the radio helper ran ``int(current)`` on the
typed value. The save validation already refuses it by question;
the page must come back with that refusal and save nothing. The
same helper renders ``work_related``, so it is pinned too.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentRadioTypedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co4582",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr4582",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site4582"))
        self.base = {
            "employee_name": "Worker4582",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall4582",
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
        try:
            return conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        finally:
            conn.close()

    def test_mistyped_radio_answers_refused_not_500(self):
        cases = (
            ({"new_case": "yes"}, "Answer question 1: is it a new case?"),
            ({"work_related": "yes"}, "Answer question 2: is it work-related?"),
        )
        for overrides, refusal in cases:
            with self.subTest(overrides=overrides):
                s, _h, b = self.c.post("/incidents/new", dict(self.base, **overrides))
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn(refusal, b)
                self.assertEqual(self.rows(), 0)

    def test_offered_radio_answers_still_record(self):
        s, _h, b = self.c.post("/incidents/new", self.base)
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.rows(), 1)


if __name__ == "__main__":
    unittest.main()
