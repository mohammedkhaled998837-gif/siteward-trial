"""Lone-worker correction history named in CSV export.

Hand calculation first (today 2027-01-11): Ann2561 alone
2027-01-10 08:00-12:00, entered interval 60 minutes, slots due
09:00, 10:00, 11:00, 12:00; 08:55 check-in meets 09:00, so
3 missed. Contact written Nadja2561, corrected to Nadia2561
(roster spelling2561), then to Nadia Adel2561 (full name2561).
Missed slots stay 3; CSV correction_note names both
corrections old -> new with both reasons. Blank and no-reason
corrections refused, nothing stored.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneCsvHistoryWd2561Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2561','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A2561','Ann2561',1,'2026-06-01')"
        )
        conn.commit()
        conn.close()
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": "1",
                "site_id": "1",
                "work_date": "2027-01-10",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadja2561",
                "location": "Gate2561",
                "task": "Gate watch2561",
            },
        )
        conn = sqlite3.connect(self.db)
        self.shift_id = conn.execute("SELECT id FROM lone_worker_shifts").fetchone()[0]
        conn.close()
        self.post_ok(
            f"/lone-workers/{self.shift_id}/check-in",
            {
                "checked_at": "2027-01-10T08:55",
                "method": "phone2561",
                "taken_by": "Nadia2561",
                "note": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return body

    def correct(self, contact: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/lone-workers/{self.shift_id}/correct-contact",
            {"contact_name": contact, "reason": reason},
        )
        return status, body

    def test_correction_history_named_in_csv(self) -> None:
        for contact, reason in (("", "typo2561"), ("Nadia2561", "")):
            status, refusal = self.correct(contact, reason)
            self.assertFalse(status.startswith("303"), (contact, status))
            self.assertIn("nothing was saved", refusal)
        self.assertIn("contact Nadja2561", self.get("/"))
        status, _body = self.correct("Nadia2561", "roster spelling2561")
        self.assertTrue(status.startswith("303"), status)
        status, _body = self.correct("Nadia Adel2561", "full name2561")
        self.assertTrue(status.startswith("303"), status)
        body = self.get("/")
        self.assertIn("contact Nadia Adel2561", body)
        self.assertIn("3 missed check-ins", body)
        rows = list(
            csv.DictReader(
                io.StringIO(self.get("/lone-workers.csv?as_of=2027-01-11T09:00"))
            )
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [r["status"] for r in rows], ["met", "missed", "missed", "missed"]
        )
        for row in rows:
            history = row["correction_note"]
            self.assertIn("Nadja2561 to Nadia2561", history)
            self.assertIn("roster spelling2561", history)
            self.assertIn("Nadia2561 to Nadia Adel2561", history)
            self.assertIn("full name2561", history)


if __name__ == "__main__":
    unittest.main()
