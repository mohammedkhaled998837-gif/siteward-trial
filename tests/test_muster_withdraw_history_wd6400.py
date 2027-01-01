"""Muster withdraw/restore keep their history.

Hand calculation first (today 2027-01-11): drill DR-6400 on
2027-01-08, expected 5, accounted 4, missing 1, cadence 90.
Named muster: Sara6400 accounted at Gate A, Omar6400 missing at
Gate B, so named 2, accounted 1, missing 1. Withdrawing Omar6400
("entered twice6400", Dana6400) leaves named live 1, missing 0.
Restoring him ("roster confirmed6400", Layla6400) returns named
live 2, missing 1, and the history must keep both lines on the
screen and in the muster CSV. A second withdrawal ("left
site6400") keeps all three lines.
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


class MusterWithdrawHistoryWd6400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Muster Site6400",
                "street_address": "4 Alarm Way",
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
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-6400",
                "site_id": "1",
                "drill_date": "2027-01-08",
                "kind": "fire",
                "conducted_by": "Mona6400",
                "scenario": "Workshop fire",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": "5",
                "accounted_headcount": "4",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])
        for person, point, status in (
            ("Sara6400", "Gate A", "accounted"),
            ("Omar6400", "Gate B", "missing"),
        ):
            self.post_ok(
                f"/drills/{self.pk}",
                {
                    "form": "muster",
                    "person_name": person,
                    "muster_point": point,
                    "status": status,
                    "counted_by": "Warden6400",
                    "counted_at": "09:42",
                },
            )
        self.omar = int(
            self.sql("SELECT id FROM drill_muster WHERE person_name='Omar6400'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def transition(self, form: str, reason: str, actor: str) -> None:
        self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": form,
                "entry_id": str(self.omar),
                "reason": reason,
                "actor": actor,
                "event_date": "2027-01-11",
            },
        )

    def live(self) -> tuple[int, int]:
        rows = self.sql(
            "SELECT COUNT(*), SUM(status='missing') FROM drill_muster WHERE withdrawn=0"
        )
        return int(rows[0][0]), int(rows[0][1] or 0)

    def test_withdraw_restore_history_kept(self) -> None:
        self.assertEqual(self.live(), (2, 1))
        self.transition("muster_withdraw", "entered twice6400", "Dana6400")
        self.assertEqual(self.live(), (1, 0))
        self.transition("muster_restore", "roster confirmed6400", "Layla6400")
        self.assertEqual(self.live(), (2, 1))

        body = self.get_ok(f"/drills/{self.pk}")
        self.assertIn("entered twice6400", body)
        self.assertIn("Dana6400", body)
        self.assertIn("roster confirmed6400", body)
        self.assertIn("Layla6400", body)

        rows = list(
            csv.DictReader(io.StringIO(self.get_ok(f"/drills/{self.pk}/muster.csv")))
        )
        omar = [r for r in rows if r["person_name"] == "Omar6400"]
        self.assertEqual(len(omar), 1)
        self.assertIn("entered twice6400", omar[0]["history"])
        self.assertIn("roster confirmed6400", omar[0]["history"])

        self.transition("muster_withdraw", "left site6400", "Dana6400")
        self.assertEqual(self.live(), (1, 0))
        history = str(
            self.sql("SELECT history FROM drill_muster WHERE id=?", (self.omar,))[0][0]
        )
        for text in ("entered twice6400", "roster confirmed6400", "left site6400"):
            self.assertIn(text, history)


if __name__ == "__main__":
    unittest.main()
