"""Lift plan withdraw/restore history stays named.

Hand calculation first (today 2027-01-11): LP-9200 load 10 t on
chart 20 t = 50.00% of chart, planned 2027-01-12, approved by
Dana9200 on 2027-01-10, status approved. Withdrawn 2027-01-11
for entered twice9200 by Mona9200, restored 2027-01-11 for
chart confirmed9200 by Omar9200: status approved once again,
50.00% stands, and both events stay named with reason, actor
and date on the detail screen and in lifts.csv. A second
withdraw for wrong crane9200 by Layla9200 leaves all three
events named.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftWithdrawHistoryWd9200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def csv_row(self) -> dict[str, str]:
        rows = list(csv.DictReader(io.StringIO(self.get("/lifts.csv"))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_withdraw_and_restore_stay_named(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Yard9200",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts",
            {
                "plan_id": "LP-9200",
                "site_id": "1",
                "crane": "TC-9200",
                "load_description": "Beam9200",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar9200",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana9200",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("50.00% of chart", self.get("/lifts/1"))
        self.assertEqual(self.csv_row()["status"], "approved")

        status, _ = self.post(
            "/lifts/1",
            {
                "form": "withdraw",
                "reason": "entered twice9200",
                "actor": "Mona9200",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertEqual(self.csv_row()["status"], "withdrawn")

        status, _ = self.post(
            "/lifts/1",
            {
                "form": "restore",
                "reason": "chart confirmed9200",
                "actor": "Omar9200",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        row = self.csv_row()
        self.assertEqual(row["status"], "approved")
        self.assertEqual(row["percent_of_chart"], "50.00")
        detail = self.get("/lifts/1")
        for needle in (
            "entered twice9200",
            "Mona9200",
            "chart confirmed9200",
            "Omar9200",
        ):
            self.assertIn(needle, detail)
            self.assertIn(needle, row["correction_note"])

        status, _ = self.post(
            "/lifts/1",
            {
                "form": "withdraw",
                "reason": "wrong crane9200",
                "actor": "Layla9200",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        detail = self.get("/lifts/1")
        for needle in (
            "entered twice9200",
            "chart confirmed9200",
            "wrong crane9200",
            "Layla9200",
        ):
            self.assertIn(needle, detail)
            self.assertIn(needle, row["correction_note"])


if __name__ == "__main__":
    unittest.main()
