"""A sex typed outside M/F on the incident form is refused by name.

Hand numbers (today 2027-01-11): case 2027-01-06, new case,
work-related, medical treatment beyond first aid, 0 days away,
0 restriction days, injury. Sex "X" refused naming X with 0 rows
stored; sex "f" stands stored "F", recordable, case 2027-01;
editing it to "X" refused and stored sex stays "F"; editing to
blank (unknown, as the ITA spec allows) stands stored blank.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentSexChoice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CoSex2310s48",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MgrSex2310s48",
                "safety_manager_since": "2026-01-01",
            },
        )
        s, _h, b = self.c.post(
            "/sites",
            dict(SITE_ANSWERS, name="Alpha2310s48", opened_date="2026-12-01"),
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.base = {
            "site_id": "1",
            "employee_name": "Worker2310s48",
            "incident_date": "2027-01-06",
            "learned_date": "2027-01-06",
            "description": "cut sex2310s48",
            "new_case": "1",
            "work_related": "1",
            "medical_beyond_first_aid": "1",
            "days_away": "0",
            "restriction_days": "0",
            "case_type": "injury",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        out = conn.execute("SELECT * FROM incidents ORDER BY id").fetchall()
        conn.close()
        return out

    def test_sex_outside_m_f_refused_add_and_edit(self):
        s, _h, b = self.c.post("/incidents/new", dict(self.base, sex="X"))
        self.assertFalse(str(s).startswith("303"), (s, b))
        self.assertIn("must be M or F (or blank if unknown)", b)
        self.assertEqual(self.rows(), [])

        s, _h, b = self.c.post("/incidents/new", dict(self.base, sex="f"))
        self.assertTrue(str(s).startswith("303"), (s, b))
        row = self.rows()[0]
        self.assertEqual(row["sex"], "F")
        self.assertEqual(row["recordable"], 1)
        self.assertEqual(row["case_number"], "2027-01")

        s, _h, b = self.c.post(f"/incidents/{row['id']}/edit", dict(self.base, sex="X"))
        self.assertFalse(str(s).startswith("303"), (s, b))
        self.assertIn("must be M or F (or blank if unknown)", b)
        self.assertEqual(self.rows()[0]["sex"], "F")

        s, _h, b = self.c.post(f"/incidents/{row['id']}/edit", dict(self.base, sex=""))
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.rows()[0]["sex"], "")


if __name__ == "__main__":
    unittest.main()
