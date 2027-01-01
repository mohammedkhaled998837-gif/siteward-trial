"""JHA corrected/restored into identical standing analysis refused.

Hand calculation first (today 2027-01-11): site Alpha0925L8 opened
2026-12-01. JHA-A0925L8 task Deck pour0925L8 at Level 30925L8,
preparer Mona0925L8, prepared 2027-01-04, review due 2027-04-10:
live 1. JHA-B0925L8 identical except preparer Omar0925L8: live 2.
Correcting B's preparer to Mona0925L8 (or mona0925l8) is refused
naming JHA-A0925L8; preparer stays Omar0925L8, live 2. Correcting
to Petra0925L8 stands. JHA-C0925L8 identical to A except location
Level 40925L8: live 3; correcting its location to Level 30925L8
is refused naming JHA-A0925L8, location stands, live 3.
Withdrawing A (live 2) and re-recording identical JHA-D0925L8
(live 3) then restoring A is refused naming JHA-D0925L8; A stays
withdrawn, live 3, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaIdenticalWatchdog0925l8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0925L8",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "jha_id": "JHA-A0925L8",
            "site_id": "1",
            "task": "Deck pour0925L8",
            "location": "Level 30925L8",
            "prepared_by": "Mona0925L8",
            "prepared_date": "2027-01-04",
            "review_due_date": "2027-04-10",
        }
        fields.update(over)
        status, _h, body = self.c.post("/jha", fields)
        return str(status), str(body)

    def pk(self, jha_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM job_hazard_analyses WHERE jha_id='{jha_id}'")[0][
                0
            ]
        )

    def counts(self) -> tuple[int, int]:
        live = int(
            self.sql(
                "SELECT COUNT(*) FROM job_hazard_analyses WHERE status != 'withdrawn'"
            )[0][0]
        )
        withdrawn = int(
            self.sql(
                "SELECT COUNT(*) FROM job_hazard_analyses WHERE status = 'withdrawn'"
            )[0][0]
        )
        return live, withdrawn

    def field(self, jha_id: str, column: str) -> str:
        return str(
            self.sql(
                f"SELECT {column} FROM job_hazard_analyses WHERE jha_id='{jha_id}'"
            )[0][0]
        )

    def test_correct_and_restore_into_identical_refused(self) -> None:
        status, body = self.create()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 0))

        status, body = self.create(jha_id="JHA-B0925L8", prepared_by="Omar0925L8")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (2, 0))
        b_pk = self.pk("JHA-B0925L8")

        for spelling in ("Mona0925L8", "mona0925l8"):
            status, _h, body = self.c.post(
                f"/jha/{b_pk}",
                {
                    "form": "correct_prepared_by",
                    "prepared_by": spelling,
                    "reason": "name fix0925L8",
                },
            )
            self.assertFalse(status.startswith("303"), (spelling, status))
            self.assertIn("JHA-A0925L8", body)
            self.assertIn("already recorded", body)
            self.assertEqual(self.field("JHA-B0925L8", "prepared_by"), "Omar0925L8")
            self.assertEqual(self.counts(), (2, 0))

        status, _h, body = self.c.post(
            f"/jha/{b_pk}",
            {
                "form": "correct_prepared_by",
                "prepared_by": "Petra0925L8",
                "reason": "name fix0925L8",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.field("JHA-B0925L8", "prepared_by"), "Petra0925L8")
        self.assertEqual(self.counts(), (2, 0))

        status, body = self.create(jha_id="JHA-C0925L8", location="Level 40925L8")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (3, 0))
        status, _h, body = self.c.post(
            f"/jha/{self.pk('JHA-C0925L8')}",
            {
                "form": "correct_location",
                "location": "Level 30925L8",
                "reason": "floor fix0925L8",
                "actor": "Mona0925L8",
                "event_date": "2027-01-10",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("JHA-A0925L8", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.field("JHA-C0925L8", "location"), "Level 40925L8")
        self.assertEqual(self.counts(), (3, 0))

        a_pk = self.pk("JHA-A0925L8")
        status, _h, body = self.c.post(
            f"/jha/{a_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0925L8",
                "actor": "Mona0925L8",
                "event_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (2, 1))

        status, body = self.create(jha_id="JHA-D0925L8")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (3, 1))

        status, _h, body = self.c.post(
            f"/jha/{a_pk}",
            {
                "form": "restore",
                "reason": "restore0925L8",
                "actor": "Mona0925L8",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("JHA-D0925L8", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.field("JHA-A0925L8", "status"), "withdrawn")
        self.assertEqual(self.counts(), (3, 1))


if __name__ == "__main__":
    unittest.main()
