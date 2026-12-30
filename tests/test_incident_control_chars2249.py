"""Control characters in incident fields are refused by name.

The length caps guard size, but a pasted binary column shift froze
NUL/escape bytes into the injured employee's name and the 301
narrative printed on Forms 300/301. Each such field is refused
naming the field and the character code, with nothing saved; tab,
and newline in the long-text fields, are ordinary text.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentControlCharTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2249",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr2249",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site2249"))
        self.base = {
            "employee_name": "Worker2249",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall2249",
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

    def test_control_chars_refused_named_nothing_saved(self):
        cases = (
            ({"employee_name": "Worker\x00A"}, "Employee name", "U+0000"),
            ({"location": "Bay\x07 4"}, "Where the event occurred", "U+0007"),
            ({"description": "fall\x1b[31m"}, "Description", "U+001B"),
            ({"body_part": "left\x0bwrist"}, "Body part", "U+000B"),
            ({"completed_phone": "555\x7f0100"}, "Completed-by phone", "U+007F"),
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
                employee_name="عامل2249",
                location="Bay\t4",
                description="fall2249\nsecond line",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["employee_name"], "عامل2249")
        self.assertEqual(rows[0]["description"], "fall2249\nsecond line")


if __name__ == "__main__":
    unittest.main()
