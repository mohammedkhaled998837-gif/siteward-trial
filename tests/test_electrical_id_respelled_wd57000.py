"""Respelled electrical IDs are the same record.

Hand calculation first (today 2027-01-11): installation
"EB 57000" at North57000, interval 30, in service 2027-01-04:
live 1. Recording "eb  57000" (double space) at South57000 is
refused naming "EB 57000", live stays 1; "EB 57001" at
South57000 stands, live 2. Inspection "EI 57000" on the first
installation 2027-01-04 pass: inspections 1. Recording
"ei  57000" on the second installation is refused naming
"EI 57000", inspections stay 1; "EI 57001" stands, inspections 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalIdRespelledWd57000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Electrical Site57000",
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
                "interval_basis": "site electrical plan57000",
                "decided_by": "Mona57000",
                "in_service_date": "2027-01-04",
                "notes": "",
            },
        )

    def inspect(
        self, pk: int, inspection_id: str, day: str, inspector: str
    ) -> tuple[str, str]:
        return self.post(
            f"/electrical-board/{pk}",
            {
                "form": "inspect",
                "inspection_id": inspection_id,
                "inspected_date": day,
                "inspector": inspector,
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def count(self, table: str) -> int:
        return int(self.sql(f"SELECT COUNT(*) FROM {table}")[0][0])

    def test_respelled_ids_refused_naming_standing(self) -> None:
        status, _body = self.install("EB 57000", "North57000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count("electrical_installations"), 1)

        status, body = self.install("eb  57000", "South57000")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("EB 57000", body)
        self.assertEqual(self.count("electrical_installations"), 1)

        status, _body = self.install("EB 57001", "South57000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count("electrical_installations"), 2)

        status, _body = self.inspect(1, "EI 57000", "2027-01-04", "Sara57000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count("electrical_inspections"), 1)

        status, body = self.inspect(2, "ei  57000", "2027-01-05", "Omar57000")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("EI 57000", body)
        self.assertEqual(self.count("electrical_inspections"), 1)

        status, _body = self.inspect(2, "EI 57001", "2027-01-05", "Omar57000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count("electrical_inspections"), 2)


if __name__ == "__main__":
    unittest.main()
