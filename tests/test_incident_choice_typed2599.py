"""Incident exception/special-criterion choices are read as typed.

Both are closed choice lists on the form (1904.5(b)(2) exceptions,
1904.8-1904.11 special criteria). A typed value the form never
offered used to be stored verbatim and ignored by the decision, so
the case froze a bogus choice with no effect. Only an offered
choice (or empty for none) records; anything else is refused by
name and nothing is saved.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentChoiceTypedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2599",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr2599",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site2599"))
        self.base = {
            "employee_name": "Worker2599",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall2599",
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

    def test_typed_choice_values_refused_named_nothing_saved(self):
        cases = (
            ({"special_criterion": "banana"}, "Special recording criterion", "banana"),
            (
                {"special_criterion": "needlestickk"},
                "Special recording criterion",
                "needlestickk",
            ),
            (
                {"work_related_exception": "EATING"},
                "Work-related exception",
                "EATING",
            ),
            (
                {"work_related_exception": "\x0beating"},
                "Work-related exception",
                "U+000B",
            ),
            (
                {"special_criterion": "hearing_loss\x85"},
                "Special recording criterion",
                "U+0085",
            ),
            (
                {"work_related_exception": "<script>2599"},
                "Work-related exception",
                "&lt;script&gt;2599",
            ),
        )
        for overrides, label, typed in cases:
            with self.subTest(label=label, typed=typed):
                s, _h, b = self.c.post("/incidents/new", dict(self.base, **overrides))
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn(label, b)
                self.assertIn(typed, b)
                self.assertEqual(self.rows(), [])

    def test_offered_choices_and_absent_record(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                work_related="0",
                work_related_exception="eating",
                days_away="0",
                medical_beyond_first_aid="",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["work_related_exception"], "eating")
        self.assertEqual(rows[0]["recordable"], 0)
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                employee_name="Worker2599b",
                incident_date="2027-03-12",
                learned_date="2027-03-13",
                description="stick2599",
                special_criterion="needlestick",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["special_criterion"], "needlestick")
        self.assertEqual(rows[1]["privacy_case"], 1)


if __name__ == "__main__":
    unittest.main()
