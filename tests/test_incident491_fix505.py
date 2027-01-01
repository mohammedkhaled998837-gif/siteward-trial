"""Breaker 491 defect A/A2: future incident dates were stored.

With today 2035-06-01, incident_date=2099-01-01 (learned/completed
2099 too) was stored 303 recordable J with case number 2099-01, and
a past incident with date_of_death=2099-01-01 was stored outcome G.
A recorded case date more than 366 days ahead -- incident, learned,
date of death, 301 completed -- must be refused naming every such
date at once, with nothing saved, on create and on edit, like the
done-inspection/observation/plan/handover horizon. A case dated
exactly at the horizon still saves.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

TODAY = date(2035, 6, 1)
HORIZON = (TODAY + timedelta(days=366)).isoformat()  # 2036-06-01
BEYOND = (TODAY + timedelta(days=367)).isoformat()  # 2036-06-02


class Incident491Fix505(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: TODAY))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co505",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr505",
                "safety_manager_since": "2035-01-01",
            },
        )
        self.c.post("/sites", dict(SITE_ANSWERS, name="Site505"))
        self.base = {
            "employee_name": "Worker505",
            "site_id": "1",
            "incident_date": "2035-05-10",
            "learned_date": "2035-05-11",
            "description": "fall505",
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
            "case_type": "injury",
            "medical_beyond_first_aid": "1",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        conn = sqlite3.connect(self.db)
        got = conn.execute(
            "SELECT incident_date, learned_date, date_of_death, "
            "completed_date, recordable, outcome, case_number "
            "FROM incidents ORDER BY id"
        ).fetchall()
        conn.close()
        return got

    def test_future_incident_refused_all_dates_named_nothing_saved(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                incident_date="2099-01-01",
                learned_date="2099-01-02",
                completed_date="2099-01-03",
            ),
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        for needle in (
            "incident_date",
            "2099-01-01",
            "learned_date",
            "2099-01-02",
            "completed_date",
            "2099-01-03",
        ):
            self.assertIn(needle, b)
        self.assertEqual(self.rows(), [])

    def test_future_death_date_refused_named_nothing_saved(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                incident_date="2035-02-10",
                learned_date="2035-02-11",
                death="1",
                date_of_death="2099-01-01",
            ),
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        for needle in ("date_of_death", "2099-01-01"):
            self.assertIn(needle, b)
        self.assertEqual(self.rows(), [])

    def test_learned_and_completed_beyond_horizon_refused(self):
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(self.base, learned_date=BEYOND, completed_date=BEYOND),
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        for needle in ("learned_date", "completed_date", BEYOND):
            self.assertIn(needle, b)
        self.assertEqual(self.rows(), [])

    def test_case_at_horizon_refused_after_today(self):
        # A case already happened: any date after today is refused,
        # horizon or not.
        s, _h, b = self.c.post(
            "/incidents/new",
            dict(
                self.base,
                incident_date=HORIZON,
                learned_date=HORIZON,
                completed_date=HORIZON,
            ),
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        self.assertIn("after today", b)
        self.assertEqual(self.rows(), [])

    def test_edit_to_future_refused_stored_unchanged_then_correction(self):
        s, _h, b = self.c.post("/incidents/new", dict(self.base))
        self.assertTrue(str(s).startswith("303"), (s, b))
        before = self.rows()
        s, _h, b = self.c.post(
            "/incidents/1/edit",
            dict(
                self.base,
                incident_date="2099-01-01",
                learned_date="2099-01-02",
                death="1",
                date_of_death="2099-01-03",
            ),
        )
        self.assertTrue(str(s).startswith("200"), (s, b))
        for needle in ("incident_date", "2099-01-01", "date_of_death", "2099-01-03"):
            self.assertIn(needle, b)
        self.assertEqual(self.rows(), before)
        s, _h, b = self.c.post(
            "/incidents/1/edit", dict(self.base, learned_date="2035-05-12")
        )
        self.assertTrue(str(s).startswith("303"), (s, b))
        self.assertEqual(self.rows()[0][1], "2035-05-12")


if __name__ == "__main__":
    unittest.main()
