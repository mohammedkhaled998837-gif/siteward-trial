"""Incident tick-box flags are read as typed, never guessed.

Every tick-box on the incident form sends value 1 when ticked and
is absent when not. Any other typed value (death=0,
privacy_case=no, undecided=banana) used to be read as ticked, so
the case recorded the opposite of what was typed. Only 1 ticks;
absent is unticked; anything else is refused by name and nothing
is saved.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentFlagTypedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2525",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr2525",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site2525"))
        self.base = {
            "employee_name": "Worker2525",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall2525",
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

    def test_typed_flag_values_refused_named_nothing_saved(self):
        cases = (
            ({"death": "0"}, "Death", "0"),
            ({"privacy_case": "no"}, "Privacy concern case", "no"),
            ({"undecided": "banana"}, "undecided", "banana"),
            ({"restricted": "0"}, "Restricted work", "0"),
            ({"treated_in_er": "on"}, "emergency room", "on"),
            ({"amputation": "2"}, "Amputation", "2"),
            ({"confirm_separate_case": "0"}, "separate case", "0"),
        )
        for overrides, label, typed in cases:
            with self.subTest(label=label):
                s, _h, b = self.c.post("/incidents/new", dict(self.base, **overrides))
                self.assertTrue(str(s).startswith("200"), (s, b))
                self.assertIn(label, b)
                self.assertIn(typed, b)
                self.assertEqual(self.rows(), [])

    def test_absent_unticked_and_one_ticked_record(self):
        s, _h, b = self.c.post("/incidents/new", dict(self.base))
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["death"], 0)
        self.assertEqual(rows[0]["privacy_case"], 0)
        self.assertEqual(rows[0]["inpatient"], 0)
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                employee_name="Worker2525b",
                incident_date="2027-03-12",
                learned_date="2027-03-13",
                privacy_case="1",
                inpatient="1",
            ),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        rows = self.rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["privacy_case"], 1)
        self.assertEqual(rows[1]["inpatient"], 1)


if __name__ == "__main__":
    unittest.main()
