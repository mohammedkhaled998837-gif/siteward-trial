"""A late death must not move the 24-hour severe-event anchor.

Hand numbers: incident 2027-03-01, learned 2027-03-02, in-patient
hospitalization, death 2027-04-15 is 45 days after the incident,
outside the 30-day 1904.39 fatality window, so there is no 8-hour
duty; the only severe duty is the 24-hour inpatient one anchored
2027-03-02, and the 7-day entry window ended 2027-03-09. Closing
2027-04-15 or 2027-04-16 with no owner therefore stands. Control:
death 2027-03-31 is 30 days after, inside the window, so the
8-hour duty anchors on the death and closure that day with no
owner is refused naming the death date.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import rules
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class SevereAnchorLateDeath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 16)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CoAnchor2310s28",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MgrAnchor2310s28",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="SiteAnchor2310s28"))
        self.base = {
            "employee_name": "WorkerAnchor2310s28",
            "site_id": "1",
            "incident_date": "2027-03-01",
            "learned_date": "2027-03-02",
            "description": "fall severe anchor late death",
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
            "case_type": "injury",
            "inpatient": "1",
            "death": "1",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, **over):
        fields = {k: v for k, v in dict(self.base, **over).items() if v is not None}
        s, _h, b = self.c.post("/incidents/new", fields)
        self.assertTrue(str(s).startswith("303"), (s, b))
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM incidents ORDER BY id DESC LIMIT 1"
        ).fetchone()
        conn.close()
        return row

    def close(self, closed_date):
        return self.c.post(
            "/sites/1/close",
            {"closed_date": closed_date, "closure_reason": "done2310s28"},
        )

    def closed_date(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT closed_date FROM sites WHERE id=1").fetchone()
        conn.close()
        return row[0]

    def test_late_death_closure_on_death_day_stands(self):
        row = self.add(date_of_death="2027-04-15")
        self.assertEqual((row["recordable"], row["outcome"]), (1, "G"))
        self.assertEqual(rules.severe_event_hours(row), 24)
        self.assertEqual(rules.severe_event_anchor(row), date(2027, 3, 2))
        s, _h, b = self.close("2027-04-15")
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.closed_date(), "2027-04-15")

    def test_late_death_closure_day_after_death_stands(self):
        self.add(date_of_death="2027-04-15")
        s, _h, b = self.close("2027-04-16")
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.closed_date(), "2027-04-16")

    def test_reportable_death_still_anchors_on_death(self):
        row = self.add(date_of_death="2027-03-31")
        self.assertEqual(rules.severe_event_hours(row), 8)
        self.assertEqual(rules.severe_event_anchor(row), date(2027, 3, 31))
        s, _h, b = self.close("2027-03-31")
        self.assertTrue(str(s).startswith("200"), (s, b))
        self.assertIn("Nothing was saved", b)
        self.assertIn("1904.39", b)
        self.assertIn("2027-03-31", b)
        self.assertEqual(self.closed_date(), "")

    def test_late_death_alone_has_no_anchor(self):
        row = self.add(date_of_death="2027-04-15", inpatient=None)
        self.assertIsNone(rules.severe_event_hours(row))
        self.assertIsNone(rules.severe_event_anchor(row))


if __name__ == "__main__":
    unittest.main()
