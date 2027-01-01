"""Lone shift contact typo corrected from the screen (wd2447).

Hand calculation first (today 2027-01-11): Ann2447 works alone
2027-01-10 08:00-12:00, entered interval 60 minutes, so
check-ins are due 09:00, 10:00, 11:00 and 12:00. Her 08:55
check-in meets 09:00; with no further check-in and no safe
return, 3 slots are missed. The contact was written
"Nadja2447"; the person who must be called is Nadia2447.
Correcting the contact with a written reason must name
Nadia2447 on Today and on the shift page, keep the old
spelling and reason named on the page, and leave the 3 missed
slots exactly as they were. Blank, unchanged and reasonless
corrections are refused by name and change nothing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneContactCorrectedWd2447Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2447','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A2447','Ann2447',1,'2026-06-01')"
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
                "contact_name": "Nadja2447",
                "location": "Gate2447",
                "task": "Gate watch2447",
            },
        )
        conn = sqlite3.connect(self.db)
        self.shift_id = conn.execute("SELECT id FROM lone_worker_shifts").fetchone()[0]
        conn.close()
        self.post_ok(
            f"/lone-workers/{self.shift_id}/check-in",
            {
                "checked_at": "2027-01-10T08:55",
                "method": "phone2447",
                "taken_by": "Nadia2447",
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

    def test_contact_typo_corrected_missed_slots_unchanged(self) -> None:
        body = self.get("/")
        self.assertIn("Ann2447", body)
        self.assertIn("contact Nadja2447", body)
        self.assertIn("3 missed check-ins", body)

        for contact, reason in (
            ("", "typo2447"),
            ("Nadja2447", "typo2447"),
            ("Nadia2447", ""),
        ):
            status, refusal = self.correct(contact, reason)
            self.assertFalse(status.startswith("303"), (contact, status))
            self.assertIn("nothing was saved", refusal)
        self.assertIn("contact Nadja2447", self.get("/"))

        status, _body = self.correct("Nadia2447", "roster spelling2447")
        self.assertTrue(status.startswith("303"), status)

        body = self.get("/")
        self.assertIn("Ann2447", body)
        self.assertIn("contact Nadia2447", body)
        self.assertIn("3 missed check-ins", body)
        self.assertNotIn("Nadja2447", body)

        page = self.get(f"/lone-workers/{self.shift_id}")
        self.assertIn("Nadia2447", page)
        self.assertIn("Nadja2447", page)
        self.assertIn("roster spelling2447", page)


if __name__ == "__main__":
    unittest.main()
