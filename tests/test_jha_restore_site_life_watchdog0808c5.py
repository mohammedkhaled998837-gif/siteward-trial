"""Withdrawn JHA and site closure/restore (watchdog0808c5).

Hand calculation first (today 2027-01-11): Alpha0808c5 opened
2026-12-01, JHA-A0808C5 prepared 2027-01-09 by Mona0808c5.
Withdrawn, then Alpha0808c5 closes 2027-01-08: a withdrawn
analysis does not block closure, live stays 0. Restoring it is
refused naming Alpha0808c5 and 2027-01-08; it stays withdrawn.
Control: Beta0808c5, JHA-B0808C5 prepared 2027-01-07 by
Omar0808c5; withdrawn, Beta0808c5 closes 2027-01-08, restore
stands (inside site life): live at Beta0808c5 = 1. A live
analysis still blocks: Gamma0808c5 with live JHA-G0808C5
prepared 2027-01-09 cannot close 2027-01-08.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaRestoreSiteLifeWatchdog0808c5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0808c5", "Beta0808c5", "Gamma0808c5"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def jha(self, jha_id: str, site_id: str, prepared: str, due: str, by: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": site_id,
                "task": "Deck0808c5",
                "location": "Level0808c5",
                "prepared_by": by,
                "prepared_date": prepared,
                "review_due_date": due,
            },
        )
        return int(
            self.sql(
                "SELECT id FROM job_hazard_analyses WHERE jha_id='" + jha_id + "'"
            )[0][0]
        )

    def live(self, site_id: int) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM job_hazard_analyses "
                f"WHERE site_id={site_id} AND status != 'withdrawn'"
            )[0][0]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0808c5",
                "actor": "Dana0808c5",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0808c5"},
        )
        return str(status), str(body)

    def test_withdrawn_jha_closure_and_restore_site_life(self) -> None:
        pk = self.jha("JHA-A0808C5", "1", "2027-01-09", "2027-04-09", "Mona0808c5")
        self.assertEqual(self.live(1), 1)
        self.withdraw(pk)
        self.assertEqual(self.live(1), 0)
        status, body = self.close(1)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-08",)],
        )
        status, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0808c5",
                "actor": "Dana0808c5",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0808c5", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live(1), 0)

        pk = self.jha("JHA-B0808C5", "2", "2027-01-07", "2027-04-07", "Omar0808c5")
        self.withdraw(pk)
        status, body = self.close(2)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0808c5",
                "actor": "Dana0808c5",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(2), 1)

        self.jha("JHA-G0808C5", "3", "2027-01-09", "2027-04-09", "Mona0808c5")
        status, body = self.close(3)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=3"), [("",)])
        self.assertEqual(self.live(3), 1)


if __name__ == "__main__":
    unittest.main()
