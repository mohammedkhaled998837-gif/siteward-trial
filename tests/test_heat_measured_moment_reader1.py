"""Heat measured moment is read as the moment it names.

Hand expectation: 2026-09-05 09:00 is before 2026-12-30 12:00,
so one September reading read at the December moment is live 1
and measured-after 0. Written without its zeros
(2026-9-05 9:00) it is not the YYYY-MM-DD HH:MM moment the form
names, so it is refused by name and nothing is stored; a record
stored that way before the fix still counts at its real moment.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatMeasuredMomentReader1Tests(unittest.TestCase):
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
                "opened_date": "2026-01-01",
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

    def add(self, reading_id: str, measured_at: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": "1",
                "area": "Gate",
                "measured_at": measured_at,
                "wbgt": "30",
                "unit": "C",
                "workload": "moderate",
                "clothing_adjustment": "0",
                "measured_by": "Ana",
                "notes": "",
            },
        )
        return status, str(body)

    def test_measured_moment_counts_at_its_real_time(self) -> None:
        status, body = self.add("H-SHORT", "2026-9-05 9:00")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("measured_at", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM heat_readings"), [(0,)])

        status, body = self.add("H-SEP", "2026-09-05 09:00")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.request("GET", "/heat-board?as_of=2026-12-30+12%3A00")
        self.assertTrue(status.startswith("200"), body[-400:])
        self.assertIn("live: 1", body)
        self.assertIn("measured after as-of: 0", body)

        # A record stored without its zeros before the fix still
        # counts at the September moment it names.
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE heat_readings SET measured_at='2026-9-05 9:00' "
            "WHERE reading_id='H-SEP'"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.request("GET", "/heat-board?as_of=2026-12-30+12%3A00")
        self.assertTrue(status.startswith("200"), body[-400:])
        self.assertIn("live: 1", body)
        self.assertIn("measured after as-of: 0", body)
        self.assertIn("H-SEP", body)


if __name__ == "__main__":
    unittest.main()
