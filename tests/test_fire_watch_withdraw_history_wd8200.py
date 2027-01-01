"""Fire watch withdraw/restore history is kept, not erased.

Hand calculation first (today 2027-01-11): HW-8200 work ends
2027-01-11 10:00, entered watch 45 minutes, watch until 10:45,
status watching. Withdrawing it (reason "entered twice8200",
Mona8200, 2027-01-11) makes it withdrawn. Restoring it (reason
"permit confirmed8200", Omar8200) makes it watching again with
until 10:45 standing. Both events stay named with reason and
actor on the detail screen and in the CSV correction_note; a
restored watch does not read as if it was never withdrawn. A
second withdraw ("wrong permit8200", Layla8200) leaves all
three events named.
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


class FireWatchWithdrawHistoryWd8200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co8200",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla8200",
                "safety_manager_since": "2026-01-01",
                "hot_work_fire_watch_minutes": "45",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard8200",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
            },
        )
        self.post_ok("/companies", {"name": "OWN8200", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One,Welder,Alpha Yard8200,"
            b"2025-01-01,employee\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-8200",
                "type": "hot_work",
                "site": "Alpha Yard8200",
                "location": "Bay 8200",
                "company_id": "OWN8200",
                "issued_by": "Dan8200",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E1",
                "controls": "fire watch8200",
                "work_ended_at": "2027-01-11T10:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-8200",
                "watcher": "Sara8200",
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": "45",
            },
        )
        self.pk = int(self.sql("SELECT MAX(id) FROM fire_watches")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-500:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-500:]))
        return str(body)

    def test_withdraw_and_restore_stay_named(self) -> None:
        detail = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("watching", detail)
        self.assertIn("2027-01-11 10:45", detail)

        self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "withdraw",
                "reason": "entered twice8200",
                "actor": "Mona8200",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("withdrawn", detail)
        self.assertIn("entered twice8200", detail)

        self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "restore",
                "reason": "permit confirmed8200",
                "actor": "Omar8200",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("watching", detail)
        self.assertIn("2027-01-11 10:45", detail)
        self.assertIn("entered twice8200", detail)
        self.assertIn("Mona8200", detail)
        self.assertIn("permit confirmed8200", detail)
        self.assertIn("Omar8200", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/fire-watch.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["permit_id"], "HW-8200")
        self.assertEqual(row["status"], "watching")
        self.assertEqual(row["watch_until"], "2027-01-11 10:45")
        self.assertIn("entered twice8200", row["correction_note"])
        self.assertIn("Mona8200", row["correction_note"])
        self.assertIn("permit confirmed8200", row["correction_note"])
        self.assertIn("Omar8200", row["correction_note"])

        self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "withdraw",
                "reason": "wrong permit8200",
                "actor": "Layla8200",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("withdrawn", detail)
        for text in (
            "entered twice8200",
            "permit confirmed8200",
            "wrong permit8200",
            "Layla8200",
        ):
            self.assertIn(text, detail)


if __name__ == "__main__":
    unittest.main()
