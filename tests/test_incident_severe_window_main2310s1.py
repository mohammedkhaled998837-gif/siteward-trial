"""1904.39 severe-event banner follows its own window.

Hand numbers: incident 2027-03-01. Death 2027-03-31 is 30 days
after, inside the fatality reporting window, so the 8-hour banner
stands. Death 2027-04-01 is 31 days after, outside it: no 8-hour
banner, but the case is still recordable outcome G with counted
days 0/0. That same late death with in-patient hospitalization
shows the 24-hour banner instead. A death 2027-03-05 (4 days)
decided not work-related, and a withdrawn death case, show no
banner. An undecided death inside 30 days keeps the banner.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class IncidentSevereWindow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CoSevere2310",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MgrSevere2310",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="SiteSevere2310"))
        self.base = {
            "employee_name": "WorkerSevere2310",
            "site_id": "1",
            "incident_date": "2027-03-01",
            "learned_date": "2027-03-02",
            "description": "fall severe window",
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
            "case_type": "injury",
            "death": "1",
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

    def detail(self, incident_id):
        s, _h, b = self.c.request("GET", f"/incidents/{incident_id}")
        self.assertTrue(str(s).startswith("200"), (s, b))
        return b

    def test_death_at_30_days_keeps_8_hour_banner(self):
        row = self.add(date_of_death="2027-03-31")
        self.assertEqual(row[1:], (1, "G"))
        self.assertIn("Report to OSHA within 8 hours", self.detail(row[0]))

    def test_death_at_31_days_no_banner_still_recordable_g(self):
        row = self.add(date_of_death="2027-04-01")
        self.assertEqual(row[1:], (1, "G"))
        body = self.detail(row[0])
        self.assertNotIn("Report to OSHA within 8 hours", body)
        self.assertNotIn("Report to OSHA within 24 hours", body)
        self.assertIn("Recordable", body)

    def test_late_death_with_inpatient_shows_24_not_8(self):
        row = self.add(date_of_death="2027-04-01", inpatient="1")
        body = self.detail(row[0])
        self.assertNotIn("Report to OSHA within 8 hours", body)
        self.assertIn("Report to OSHA within 24 hours", body)

    def test_not_work_related_death_no_banner(self):
        row = self.add(date_of_death="2027-03-05", work_related="0")
        self.assertEqual(row[1], 0)
        self.assertNotIn("Report to OSHA", self.detail(row[0]))

    def test_withdrawn_death_no_banner(self):
        row = self.add(date_of_death="2027-03-05")
        self.assertIn("Report to OSHA within 8 hours", self.detail(row[0]))
        s, _h, b = self.c.post(
            f"/incidents/{row[0]}/withdraw", {"reason": "entered in error"}
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertNotIn("Report to OSHA", self.detail(row[0]))

    def test_undecided_death_inside_window_keeps_banner(self):
        row = self.add(date_of_death="2027-03-05", undecided="1")
        self.assertIn("Report to OSHA within 8 hours", self.detail(row[0]))


if __name__ == "__main__":
    unittest.main()
