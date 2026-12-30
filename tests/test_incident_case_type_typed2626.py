"""Injury/illness type choice is read as typed.

The type select is a closed choice list on the incident form. An
unoffered typed value was refused only as "Choose a valid
injury/illness type." without naming what was typed, and a
whitespace control character around an offered type was refused
with no hint of the cause. Only an offered type records; anything
else is refused by name and nothing is saved.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentCaseTypeTypedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2626",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr2626",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site2626"))
        self.base = {
            "employee_name": "Worker2626",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall2626",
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

    def test_typed_case_type_refused_named_nothing_saved(self):
        cases = (
            ("banana", "banana"),
            ("INJURY", "INJURY"),
            ("\x0binjury", "U+000B"),
            ("skin\x85", "U+0085"),
            ("<script>2626", "&lt;script&gt;2626"),
        )
        for typed, shown in cases:
            with self.subTest(typed=repr(typed)):
                s, _h, b = self.c.post(
                    "/incidents/new", dict(self.base, case_type=typed)
                )
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn("Injury/illness type", b)
                self.assertIn(shown, b)
                self.assertEqual(self.rows(), [])

    def test_offered_types_record(self):
        s, _h, b = self.c.post("/incidents/new", dict(self.base))
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["case_type"], "injury")
        self.assertEqual(rows[0]["recordable"], 1)
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                employee_name="Worker2626b",
                incident_date="2027-03-12",
                learned_date="2027-03-13",
                description="rash2626",
                case_type="skin",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["case_type"], "skin")


if __name__ == "__main__":
    unittest.main()
