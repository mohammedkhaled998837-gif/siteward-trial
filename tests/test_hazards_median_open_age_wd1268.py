"""Median open age per live open near-miss / hazard report.

Hand calculation first (today 2027-01-11):
- Live open reports reported 2027-01-10, 2027-01-04 and
  2027-01-09 are 1, 7 and 2 days old; sorted 1/2/7, the median
  age is 2 days across 3 live open reports, on the screen and in
  every CSV row (``median_open_age_days``).
- A withdrawn report reported 2026-12-12 (30 days) and a converted
  report reported 2026-12-22 (20 days) are outside it; with both
  the ages would be 1/2/7/20/30 and the median 7, not 2.
- Adding a live open report reported 2026-12-28 (14 days):
  sorted 1/2/7/14, even median (2 + 7) / 2 = 4.5 days.
- No live open report: ``undefined`` on screen and a blank CSV
  cell, never 0. Unit check: ages 3 and 6, median 4.5; empty is
  ``None``.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date
from decimal import Decimal

from siteward import store
from siteward.pages.hazards_common import median_open_age_days
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HazardMedianOpenAgeTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name, opened_date) VALUES('North Yard', '2026-01-01')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def create(self, report_id, reported_date):
        status, _h, body = self.c.post(
            "/hazards",
            {
                "report_id": report_id,
                "kind": "hazard",
                "site_id": "1",
                "reported_date": reported_date,
                "reporter": "",
                "location": "Bay 3",
                "description": f"Report {report_id}",
                "immediate_action": "Area taped off",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def report_pk(self, report_id):
        conn = store.connect(self.db)
        row = conn.execute(
            "SELECT id FROM hazard_reports WHERE report_id=?", (report_id,)
        ).fetchone()
        conn.close()
        return row[0]

    def screen(self):
        status, _h, body = self.c.request("GET", "/hazards")
        self.assertTrue(status.startswith("200"), status)
        return body

    def csv_rows(self):
        status, _h, body = self.c.request("GET", "/hazards.csv")
        self.assertTrue(status.startswith("200"), status)
        return list(csv.DictReader(io.StringIO(body)))

    def test_median_open_age_screen_and_csv(self):
        self.assertIn("Median age of the live open reports: undefined", self.screen())
        self.create("HZ-1", "2027-01-10")
        self.create("HZ-2", "2027-01-04")
        self.create("HZ-3", "2027-01-09")
        self.create("HZ-OLD", "2026-12-12")
        status, _h, body = self.c.post(
            f"/hazards/{self.report_pk('HZ-OLD')}/withdraw",
            {"reason": "Recorded in error"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.create("HZ-DONE", "2026-12-22")
        status, _h, body = self.c.post(
            f"/hazards/{self.report_pk('HZ-DONE')}/convert",
            {"title": "Fix it", "owner": "Sam", "due_date": "2027-01-20"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        body = self.screen()
        self.assertIn("Median age of the 3 live open report(s): 2 day(s)", body)
        rows = self.csv_rows()
        self.assertEqual(len(rows), 5)
        self.assertEqual({row["median_open_age_days"] for row in rows}, {"2"})
        self.create("HZ-4", "2026-12-28")
        self.assertIn(
            "Median age of the 4 live open report(s): 4.5 day(s)",
            self.screen(),
        )
        rows = self.csv_rows()
        self.assertEqual({row["median_open_age_days"] for row in rows}, {"4.5"})

    def test_median_open_age_days_unit(self):
        self.assertIsNone(median_open_age_days([]))
        self.assertEqual(median_open_age_days([6, 3]), Decimal("4.5"))
        self.assertEqual(median_open_age_days([7, 1, 2]), Decimal(2))
