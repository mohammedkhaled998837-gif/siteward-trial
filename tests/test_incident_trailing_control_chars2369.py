"""Trailing whitespace control characters in case fields refused.

VT, FF and NEL are whitespace to Python's strip, so a value typed
with one at either end used to be silently cleaned and recorded
instead of refused by name like an internal NUL or BEL. The guard
reads the value as typed; tab, and newline in long text, stay
ordinary text and a clean Arabic case records whole.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentTrailingControlCharTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2369",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr2369",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site2369"))
        self.base = {
            "employee_name": "Worker2369",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall2369",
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

    def test_trailing_control_chars_refused_named_nothing_saved(self):
        cases = (
            ({"employee_name": "Worker2369\x0b"}, "Employee name", "U+000B"),
            ({"description": "fall2369\x0c"}, "Description", "U+000C"),
            ({"location": "\x85Bay2369"}, "Where the event occurred", "U+0085"),
            ({"completed_by": "Lead2369\x0b"}, "301 completed by", "U+000B"),
            ({"job_title": "Fitter2369\x0c"}, "Job title", "U+000C"),
        )
        for overrides, field, code in cases:
            with self.subTest(field=field):
                s, _h, b = self.c.post("/incidents/new", dict(self.base, **overrides))
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn(field, b)
                self.assertIn(code, b)
                self.assertEqual(self.rows(), [])

    def test_clean_arabic_tab_newline_records(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                employee_name="عامل2369",
                location="Bay\t4",
                description="fall2369\nsecond line",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["employee_name"], "عامل2369")
        self.assertEqual(rows[0]["description"], "fall2369\nsecond line")


if __name__ == "__main__":
    unittest.main()
