"""LOTO site id as written by another program naming site 1.

Hand expectation first (today 2027-01-11, one recorded site id 1):
the site lookup already names site 1 for a site_id written
"01", "1.0" or with leading zeros, so each lock below is
recorded on site 1 (three locks, three different people and
equipment, so no duplicate-lock refusal); a site_id naming no
recorded site ("2", Arabic-Indic one) is refused by name and
saves nothing. Before the fix the insert converted the written
text with int() and crashed (500) on "1.0" and on the padded
form, after the lookup had accepted them.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoSiteIdReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Energy Site R8",
                "street_address": "1 Energy Way",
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
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def entry(self, lock_id: str, site_id: str, who: str) -> dict[str, str]:
        return {
            "lock_id": lock_id,
            "site_id": site_id,
            "equipment": f"Pump {lock_id}",
            "energy_source": "electrical",
            "isolation_point": "MCC disconnect",
            "device_kind": "lock",
            "applied_by": who,
            "applied_at": "2027-01-11 08:00",
            "work_task": "Replace seal",
            "notes": "",
        }

    def test_written_site_id_records_on_the_recorded_site(self) -> None:
        for lock_id, site_id, who in (
            ("LO-R8-1", "01", "Amal R8"),
            ("LO-R8-2", "1.0", "Omar R8"),
            ("LO-R8-3", "0" * 5000 + "1", "Sara R8"),
        ):
            status, _h, body = self.c.post("/loto", self.entry(lock_id, site_id, who))
            self.assertTrue(
                status.startswith("303"), (lock_id, site_id[:12], status, body[-400:])
            )
        self.assertEqual(
            self.sql("SELECT lock_id, site_id FROM loto_entries ORDER BY id"),
            [("LO-R8-1", 1), ("LO-R8-2", 1), ("LO-R8-3", 1)],
        )
        for lock_id, site_id in (("LO-R8-4", "2"), ("LO-R8-5", "١")):
            status, _h, body = self.c.post(
                "/loto", self.entry(lock_id, site_id, "Nadia R8")
            )
            self.assertIn("is not a recorded site", body, (lock_id, status))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loto_entries"), [(3,)])


if __name__ == "__main__":
    unittest.main()
