"""A hazard whose corrective action was withdrawn is open again.

Hand calculation first (today 2027-01-11, site Alpha2310S6 opened
2026-12-01):
- HZ-A2310S6 hazard reported 2027-01-06 (age 5 days), converted
  due 2027-01-20, then its action withdrawn: waiting again.
- HZ-B2310S6 near miss reported 2027-01-08 (age 3 days),
  converted due 2027-01-20, action open: converted.
- HZ-C2310S6 hazard reported 2027-01-10 (age 1 day), unconverted.
Live 3 (near miss 1, hazard 2); open A + C = 2; converted B = 1.
Median age of the live open reports: ages 5 and 1, (1 + 5) / 2
= 3 days. Restoring A's action: open 1, converted 2, median 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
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
}


class HazardWithdrawnActionOpenTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha2310S6", **SITE})
        for report_id, kind, reported in (
            ("HZ-A2310S6", "hazard", "2027-01-06"),
            ("HZ-B2310S6", "near_miss", "2027-01-08"),
            ("HZ-C2310S6", "hazard", "2027-01-10"),
        ):
            self.post_ok(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": kind,
                    "site_id": "1",
                    "reported_date": reported,
                    "reporter": "Dana2310S6",
                    "location": "Bay 3",
                    "description": f"Guard rail missing {report_id}",
                    "immediate_action": "Area cordoned",
                },
            )
        for pk, title in ((1, "Fit guard rail A2310S6"), (2, "Fit guard rail B2310S6")):
            self.post_ok(
                f"/hazards/{pk}/convert",
                {"title": title, "owner": "Sam2310S6", "due_date": "2027-01-20"},
            )
        self.action_a = int(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1")[0][0]
        )
        self.post_ok(
            f"/actions/{self.action_a}/withdraw",
            {"reason": "duplicate job2310S6"},
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def test_withdrawn_action_report_counts_open_everywhere(self) -> None:
        body = self.get_ok("/hazards")
        self.assertIn("3 live report(s): 1 near miss(es), 2 hazard(s)", body)
        self.assertIn("2 open, 1 converted", body)
        self.assertIn("Median age of the 2 live open report(s): 3 day(s)", body)
        detail = self.get_ok("/hazards/1")
        self.assertIn("Status: open", detail)
        self.assertIn(f"action #{self.action_a}", detail)
        self.assertIn("withdrawn", detail)
        csv_body = self.get_ok("/hazards.csv")
        rows = {line.split(",")[0]: line for line in csv_body.strip().splitlines()[1:]}
        self.assertIn(",open,", rows["HZ-A2310S6"])
        self.assertIn(",converted,", rows["HZ-B2310S6"])
        self.assertIn(",open,", rows["HZ-C2310S6"])
        for line in rows.values():
            self.assertIn(",3,", line)
        # Control: restoring the action carries the work again.
        self.post_ok(f"/actions/{self.action_a}/restore", {})
        body = self.get_ok("/hazards")
        self.assertIn("1 open, 2 converted", body)
        self.assertIn("Median age of the 1 live open report(s): 1 day(s)", body)
        self.assertIn("Status: converted", self.get_ok("/hazards/1"))
