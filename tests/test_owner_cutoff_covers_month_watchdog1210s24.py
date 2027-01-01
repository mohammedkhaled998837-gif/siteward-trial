"""Owner report cutoff must cover the frozen figures.

Hand numbers (today 2027-05-03, site Alpha1210S24 opened
2027-01-01, April hours 7200, one H case 2027-04-20):
issuing April with cutoff 2027-04-15 is refused naming the
cutoff and month end 2027-04-30, 0 owner reports frozen (the
payload covers the whole month, including the 2027-04-20 case,
so a 2027-04-15 cutoff would misstate what the figures cover).
Cutoff 2027-04-30 issues 1. Running May with cutoff 2027-05-02
is refused naming today 2027-05-03, count stays 1; cutoff
2027-05-03 issues, count 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class OwnerCutoffCoversMonth1210S24Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Owner Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Alpha1210S24", opened_date="2027-01-01")
        self.c.post("/sites", fields)
        conn = sqlite3.connect(self.db)
        self.site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('',?,'2027-04-01','2027-04-30','7200')",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO incidents(case_number,employee_name,site_id,"
            "incident_date,description,case_type,privacy_case,decided,"
            "recordable,outcome,days_away) VALUES('2027-04','H Worker',?,"
            "'2027-04-20','case','injury',0,1,1,'H',2)",
            (self.site,),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def owner_count(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT COUNT(*) FROM issued_reports WHERE kind='owner'"
        ).fetchone()[0]
        conn.close()
        return rows

    def issue(self, month, cutoff):
        return self.c.post(
            "/reports/owner/issue",
            {
                "month": month,
                "site": str(self.site),
                "issuer": "Layla Mansour",
                "cutoff": cutoff,
                "narrative_choice": "none",
                "narrative": "",
                "names_choice": "no",
                "reason": "",
            },
        )

    def test_cutoff_must_cover_frozen_month(self):
        status, _h, body = self.issue("2027-04", "2027-04-15")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("2027-04-15", body)
        self.assertIn("2027-04-30", body)
        self.assertEqual(self.owner_count(), 0)

        status, _h, body = self.issue("2027-04", "2027-04-30")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.owner_count(), 1)

        status, _h, body = self.issue("2027-05", "2027-05-02")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("2027-05-02", body)
        self.assertIn("2027-05-03", body)
        self.assertEqual(self.owner_count(), 1)

        status, _h, body = self.issue("2027-05", "2027-05-03")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.owner_count(), 2)


if __name__ == "__main__":
    unittest.main()
