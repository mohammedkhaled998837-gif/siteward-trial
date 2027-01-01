"""Respelled electrical location is the same installation.

Hand calculation first (today 2027-01-11): EB-39000 panel at
"North riser39000", interval 30, in service 2027-01-04, never
inspected: live 1, due 2027-02-03. Resubmitting the same kind at
"north  riser39000" is refused naming EB-39000, live stays 1.
"South riser39000" is a second live installation; correcting it
to the respelled north location is refused. After withdrawing
EB-39000 the respelled location registers once (live 2,
withdrawn 1) and restoring EB-39000 is refused naming the
standing registration.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalLocationRespelledWd39000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Electrical Site39000",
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
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, body = self.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return body

    def install(self, installation_id: str, location: str) -> tuple[str, str]:
        return self.post(
            "/electrical-board",
            {
                "installation_id": installation_id,
                "site_id": "1",
                "kind": "distribution_panel",
                "location": location,
                "interval_days": "30",
                "interval_basis": "site electrical plan39000",
                "decided_by": "Mona39000",
                "in_service_date": "2027-01-04",
                "notes": "",
            },
        )

    def live(self) -> tuple[int, int]:
        rows = self.sql(
            "SELECT SUM(withdrawn=0), SUM(withdrawn=1) FROM electrical_installations"
        )
        return int(rows[0][0] or 0), int(rows[0][1] or 0)

    def pk(self, installation_id: str) -> int:
        return int(
            self.sql(
                "SELECT id FROM electrical_installations "
                f"WHERE installation_id='{installation_id}'"
            )[0][0]
        )

    def test_respelled_location_refused_at_every_door(self) -> None:
        status, _body = self.install("EB-39000", "North riser39000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), (1, 0))

        status, body = self.install("EB-39000B", "north  riser39000")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("EB-39000", body)
        self.assertEqual(self.live(), (1, 0))

        status, _body = self.install("EB-39000D", "South riser39000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), (2, 0))

        south_pk = self.pk("EB-39000D")
        status, body = self.post(
            f"/electrical-board/{south_pk}",
            {
                "form": "correct",
                "kind": "distribution_panel",
                "location": "north  riser39000",
                "interval_days": "30",
                "interval_basis": "site electrical plan39000",
                "decided_by": "Mona39000",
                "in_service_date": "2027-01-04",
                "notes": "",
                "event_date": "2027-01-11",
                "actor": "Mona39000",
                "reason": "location spelling39000",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("EB-39000", body)
        self.assertEqual(
            self.sql(
                "SELECT location FROM electrical_installations "
                "WHERE installation_id='EB-39000D'"
            ),
            [("South riser39000",)],
        )

        north_pk = self.pk("EB-39000")
        self.post_ok(
            f"/electrical-board/{north_pk}",
            {
                "form": "withdraw",
                "event_date": "2027-01-11",
                "actor": "Mona39000",
                "reason": "entered twice39000",
            },
        )
        self.assertEqual(self.live(), (1, 1))

        status, _body = self.install("EB-39000C", "north  riser39000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), (2, 1))

        status, body = self.post(
            f"/electrical-board/{north_pk}",
            {
                "form": "restore",
                "event_date": "2027-01-11",
                "actor": "Mona39000",
                "reason": "sheet confirmed39000",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("EB-39000C", body)
        self.assertEqual(self.live(), (2, 1))


if __name__ == "__main__":
    unittest.main()
