"""Heat reading restored after its site closed is refused.

Hand calculation first (today 2027-01-11): Alpha0808 opened
2026-12-01. H-A0808 measured 2027-01-09 11:00, WBGT 29.5 +
clothing 0.5 = effective 30.0. Withdraw it, close Alpha0808
2027-01-08 (a withdrawn reading does not block closure), then
restore: refused naming Alpha0808 and 2027-01-08, live readings
0, CSV status withdrawn. Control Beta0808 opened 2026-12-01:
H-B0808 measured 2027-01-07 11:00, effective 30.0; withdraw,
close Beta0808 2027-01-08, restore stands (inside site life):
live readings 1, CSV status recorded, effective 30.0.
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


class HeatRestoreSiteLifeWatchdog0808c3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0808", "Beta0808"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def reading(self, reading_id: str, site_id: str, measured: str) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": site_id,
                "area": "Deck0808",
                "measured_at": measured,
                "wbgt": "29.5",
                "unit": "C",
                "workload": "moderate0808",
                "clothing_adjustment": "0.5",
                "measured_by": "Dana0808",
                "notes": "",
            },
        )

    def transition(self, pk: int, form: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/heat/{pk}",
            {
                "form": form,
                "reason": "entered twice0808",
                "actor": "Dana0808",
                "event_date": "2027-01-10",
            },
        )
        return status, str(body)

    def withdraw_close(self, pk: int, site_id: int) -> None:
        status, body = self.transition(pk, "withdraw")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0808"},
        )

    def csv_rows(self) -> dict[str, dict[str, str]]:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/heat.csv"))))
        return {row["reading_id"]: row for row in rows}

    def test_restore_outside_site_life_refused(self) -> None:
        self.reading("H-A0808", "1", "2027-01-09 11:00")
        self.withdraw_close(1, 1)
        status, body = self.transition(1, "restore")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0808", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM heat_readings WHERE withdrawn=0"), [(0,)]
        )
        self.assertEqual(self.csv_rows()["H-A0808"]["status"], "withdrawn")

        self.reading("H-B0808", "2", "2027-01-07 11:00")
        self.withdraw_close(2, 2)
        status, body = self.transition(2, "restore")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM heat_readings WHERE withdrawn=0"), [(1,)]
        )
        rows = self.csv_rows()
        self.assertEqual(rows["H-B0808"]["status"], "recorded")
        self.assertEqual(rows["H-B0808"]["effective_wbgt"], "30.0")
        self.assertEqual(rows["H-A0808"]["status"], "withdrawn")


if __name__ == "__main__":
    unittest.main()
