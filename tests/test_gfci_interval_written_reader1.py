"""GFCI test interval reads as written, by value.

Hand expectation (today 2026-12-30): an interval written with
5000 zeros before 3 is the number 3, so the item registers with
interval 3 and, in service 2026-12-01, is next due 2027-03-01.
Arabic-Indic ٣ is also 3. Arabic-Indic zero and superscript two
are refused by name and nothing is saved. Correcting the
interval with 5000 zeros before 6 stores 6.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciIntervalWrittenReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Reader Site",
                "street_address": "1 Rd",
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
        self.assertTrue(status.startswith(("200", "303")), body[-400:])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def add(self, item_id: str, interval: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": "1",
                "location": f"Gate {item_id}",
                "description": "Cord set",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Ana",
                "in_service_date": "2026-12-01",
                "test_interval_months": interval,
                "notes": "",
            },
        )
        return status, str(body)

    def test_interval_written_by_value(self) -> None:
        status, body = self.add("GF-PAD", "0" * 5000 + "3")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT test_interval_months FROM gfci_items WHERE item_id='GF-PAD'"
            ),
            [(3,)],
        )
        status, _h, body = self.c.request("GET", "/gfci")
        self.assertTrue(status.startswith("200"), body[-400:])
        self.assertIn("2027-03-01", body)

        status, body = self.add("GF-AR", "٣")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT test_interval_months FROM gfci_items WHERE item_id='GF-AR'"
            ),
            [(3,)],
        )

        for item_id, interval in (("GF-ZERO", "٠"), ("GF-SUP", "²")):
            status, body = self.add(item_id, interval)
            self.assertTrue(status.startswith("200"), (status, body[-400:]))
            self.assertIn("test_interval_months", body)
            self.assertEqual(
                self.sql(f"SELECT COUNT(*) FROM gfci_items WHERE item_id='{item_id}'"),
                [(0,)],
            )

        pk = self.sql("SELECT id FROM gfci_items WHERE item_id='GF-PAD'")[0][0]
        status, _h, body = self.c.post(
            f"/gfci/{pk}",
            {
                "form": "correct",
                "location": "Gate GF-PAD",
                "description": "Cord set",
                "test_interval_months": "0" * 5000 + "6",
                "reason": "program change",
                "actor": "Ana",
                "event_date": "2026-12-30",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT test_interval_months FROM gfci_items WHERE item_id='GF-PAD'"
            ),
            [(6,)],
        )


if __name__ == "__main__":
    unittest.main()
