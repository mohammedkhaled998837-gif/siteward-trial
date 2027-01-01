"""
Hand first, today 2027-01-11: HW-2556 work ends 10:00, entered
watch 45 minutes, until 10:45, signed 10:50. Watcher written
Saraa2556 and signer Monaa2556; correcting both spellings with
a reason keeps completed, 10:00, 45 and 10:45, and the CSV
correction_note names both old -> new with the reason, like the
watch page. Blank watcher and no reason refused, nothing stored.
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


class FireWatchCsvHistoryWd2556Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co2556",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2556",
                "safety_manager_since": "2026-01-01",
                "hot_work_fire_watch_minutes": "45",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2556",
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
        self.post_ok("/companies", {"name": "OWN2556", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One,Welder,Alpha Yard2556,"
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
                "permit_id": "HW-2556",
                "type": "hot_work",
                "site": "Alpha Yard2556",
                "location": "Bay 2556",
                "company_id": "OWN2556",
                "issued_by": "Dan2556",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E1",
                "controls": "fire watch2556",
                "work_ended_at": "2027-01-11T10:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-2556",
                "watcher": "Saraa2556",
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": "45",
            },
        )
        self.pk = int(self.sql("SELECT MAX(id) FROM fire_watches")[0][0])
        self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "complete",
                "completed_at": "2027-01-11 10:50",
                "completed_by": "Monaa2556",
            },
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-500:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-500:]))
        return str(body)

    def correct(self, watcher: str, signer: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/fire-watch/{self.pk}",
            {
                "form": "correct",
                "watcher": watcher,
                "completed_by": signer,
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": "45",
                "reason": reason,
                "actor": "Layla2556",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def test_csv_names_correction_history(self) -> None:
        _s, body = self.correct("", "Mona2556", "names spelled wrong2556")
        self.assertIn("watcher is empty", body)
        _s, body = self.correct("Sara2556", "Mona2556", "")
        self.assertIn("reason", body.lower())
        self.assertEqual(
            self.sql("SELECT watcher, completed_by FROM fire_watches"),
            [("Saraa2556", "Monaa2556")],
        )
        status, _b = self.correct("Sara2556", "Mona2556", "names spelled wrong2556")
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("Saraa2556", page)
        self.assertIn("Monaa2556", page)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/fire-watch.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["watcher"], "Sara2556")
        self.assertEqual(row["completed_by"], "Mona2556")
        self.assertEqual(row["watch_until"], "2027-01-11 10:45")
        self.assertEqual(row["status"], "completed")
        self.assertIn("watcher Saraa2556 -> Sara2556", row["correction_note"])
        self.assertIn("completed_by Monaa2556 -> Mona2556", row["correction_note"])
        self.assertIn("names spelled wrong2556", row["correction_note"])
        self.assertEqual(
            self.sql(
                "SELECT watcher, completed_by, completed_at, "
                "work_ended_at, watch_minutes FROM fire_watches"
            ),
            [("Sara2556", "Mona2556", "2027-01-11 10:50", "2027-01-11 10:00", 45)],
        )


if __name__ == "__main__":
    unittest.main()
