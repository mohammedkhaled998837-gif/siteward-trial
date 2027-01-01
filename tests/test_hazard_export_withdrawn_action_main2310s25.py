"""A hazard open again after its action was withdrawn exports
without the withdrawn action id, so its own export re-imports.

Hand calculation first (today 2027-01-11, site Alpha2310S25
opened 2026-12-01): HZ-A2310S25 reported 2027-01-06, converted
due 2027-01-20, action withdrawn, so open again (age 5 days);
HZ-B2310S25 reported 2027-01-08, converted due 2027-01-20 with
its action open, so converted; HZ-C2310S25 reported 2027-01-10,
unconverted, open (age 1 day). Live 3, open 2, converted 1;
median open age (5 + 1) / 2 = 3 days. The export reads A open
with a blank action_id, B converted naming its action, C open
blank. Importing the A and C rows into a fresh register imports
2 open reports with no action link; the converted B row alone
still imports 0, naming its live action.
"""

import csv
import io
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


class HazardExportWithdrawnActionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha2310S25", **SITE})
        for report_id, kind, reported in (
            ("HZ-A2310S25", "hazard", "2027-01-06"),
            ("HZ-B2310S25", "near_miss", "2027-01-08"),
            ("HZ-C2310S25", "hazard", "2027-01-10"),
        ):
            self.post_ok(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": kind,
                    "site_id": "1",
                    "reported_date": reported,
                    "reporter": "Dana2310S25",
                    "location": "Bay 3",
                    "description": f"Guard rail missing {report_id}",
                    "immediate_action": "Area cordoned",
                },
            )
        for pk, title in (
            (1, "Fit guard rail A2310S25"),
            (2, "Fit guard rail B2310S25"),
        ):
            self.post_ok(
                f"/hazards/{pk}/convert",
                {"title": title, "owner": "Sam2310S25", "due_date": "2027-01-20"},
            )
        self.action_a = int(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1")[0][0]
        )
        self.action_b = int(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=2")[0][0]
        )
        self.post_ok(
            f"/actions/{self.action_a}/withdraw",
            {"reason": "duplicate job2310S25"},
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

    def export_rows(self) -> list[dict[str, str]]:
        status, _h, body = self.c.request("GET", "/hazards.csv")
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        return list(csv.DictReader(io.StringIO(body)))

    def fresh_client(self) -> tuple[Client, str]:
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        client = Client(SitewardApp(db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = client.post("/sites", {"name": "Alpha2310S25", **SITE})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-600:]))
        return client, db

    def test_export_open_again_report_reimports(self) -> None:
        rows = {row["report_id"]: row for row in self.export_rows()}
        self.assertEqual(rows["HZ-A2310S25"]["status"], "open")
        self.assertEqual(rows["HZ-A2310S25"]["action_id"], "")
        self.assertEqual(rows["HZ-B2310S25"]["status"], "converted")
        self.assertEqual(rows["HZ-B2310S25"]["action_id"], str(self.action_b))
        self.assertEqual(rows["HZ-C2310S25"]["status"], "open")
        self.assertEqual(rows["HZ-C2310S25"]["action_id"], "")
        self.assertEqual(rows["HZ-A2310S25"]["median_open_age_days"], "3")

        header = list(rows["HZ-A2310S25"].keys())
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=header)
        writer.writeheader()
        writer.writerow(rows["HZ-A2310S25"])
        writer.writerow(rows["HZ-C2310S25"])
        client, db = self.fresh_client()
        try:
            status, _h, body = client.post(
                "/hazards/import",
                {"encoding": "utf-8"},
                files={"file": ("hazards.csv", out.getvalue().encode())},
            )
            self.assertTrue(status.startswith("200"), (status, body[-600:]))
            self.assertIn("2 imported", body)
            conn = sqlite3.connect(db)
            imported = conn.execute(
                "SELECT report_id, withdrawn, action_id FROM hazard_reports "
                "ORDER BY report_id"
            ).fetchall()
            conn.close()
            self.assertEqual(
                imported,
                [("HZ-A2310S25", 0, None), ("HZ-C2310S25", 0, None)],
            )
        finally:
            os.unlink(db)

        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=header)
        writer.writeheader()
        writer.writerow(rows["HZ-B2310S25"])
        client, db = self.fresh_client()
        try:
            status, _h, body = client.post(
                "/hazards/import",
                {"encoding": "utf-8"},
                files={"file": ("hazards.csv", out.getvalue().encode())},
            )
            self.assertIn("0 imported", body)
            self.assertIn(f"action #{self.action_b}", body)
        finally:
            os.unlink(db)
