"""Electrical installation restored outside site life (watchdog0816d4).

Hand calculation first (today 2027-01-11): Alpha0816D4 opened
2026-12-01, EL-A0816D4 distribution panel at Block A riser0816d4,
interval 30, in service 2027-01-09, due 2027-02-08; live at
Alpha0816D4 = 1. Withdrawn (entered twice0816d4, Dana0816D4,
2027-01-10), Alpha0816D4 closes 2027-01-08; live = 0. Restoring
is refused naming Alpha0816D4 and 2027-01-08; stays withdrawn,
live stays 0. Control: Beta0816D4 opened 2026-12-01, EL-B0816D4
in service 2027-01-07 due 2027-02-06; withdrawn, Beta0816D4
closes 2027-01-08, restore stands: live at Beta0816D4 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalRestoreSiteLifeWatchdog0816d4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0816D4", "Beta0816D4"):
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

    def install(self, installation_id: str, site_id: str, in_service: str) -> int:
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": installation_id,
                "site_id": site_id,
                "kind": "distribution_panel",
                "location": "Block A riser0816d4",
                "interval_days": "30",
                "interval_basis": "site plan0816d4",
                "decided_by": "Mona0816D4",
                "in_service_date": in_service,
                "notes": "",
            },
        )
        return int(
            self.sql(
                "SELECT id FROM electrical_installations WHERE installation_id='"
                + installation_id
                + "'"
            )[0][0]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/electrical-board/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0816d4",
                "actor": "Dana0816D4",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0816d4"},
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.install("EL-A0816D4", "1", "2027-01-09")
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM electrical_installations "
                "WHERE site_id=1 AND withdrawn=0"
            ),
            [(1,)],
        )
        self.withdraw(pk)
        self.close(1)
        status, _h, body = self.c.post(
            f"/electrical-board/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed0816d4",
                "actor": "Dana0816D4",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0816D4", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM electrical_installations "
                "WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )
        pk = self.install("EL-B0816D4", "2", "2027-01-07")
        self.withdraw(pk)
        self.close(2)
        self.post_ok(
            f"/electrical-board/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed0816d4",
                "actor": "Dana0816D4",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM electrical_installations "
                "WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
