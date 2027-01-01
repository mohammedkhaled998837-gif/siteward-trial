"""Heat reading corrected/restored into an identical standing one.

Hand calculation first (today 2027-01-11): site Alpha0928M3 opened
2026-12-01. HR-A0928M3 yard reading 2027-01-06 10:00, WBGT 28.5 C,
moderate, clothing adjustment 0, measured by Mona0928M3: live 1.
HR-B0928M3 identical except measured by Omar0928M3: live 2.
Correcting HR-B's measurer to respelled "mona0928m3" would make one
measurement stand twice, so it is refused naming HR-A0928M3 and HR-B
keeps Omar0928M3; correcting to Petra0928M3 stands. Withdrawing HR-A
(live 1) and re-recording it as HR-C0928M3 stands (live 2); restoring
HR-A beside HR-C is refused naming HR-C0928M3, HR-A stays withdrawn,
live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatIdenticalCorrectRestoreWatchdog0928M3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0928M3",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def reading(self, reading_id: str, measured_by: str) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": "1",
                "area": "Yard0928M3",
                "measured_at": "2027-01-06 10:00",
                "wbgt": "28.5",
                "unit": "C",
                "workload": "moderate",
                "clothing_adjustment": "0",
                "measured_by": measured_by,
                "notes": "",
            },
        )

    def pk(self, reading_id: str) -> int:
        return int(
            self.sql("SELECT id FROM heat_readings WHERE reading_id=?", (reading_id,))[
                0
            ][0]
        )

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM heat_readings WHERE withdrawn=0")[0][0]
        )

    def test_correct_and_restore_into_identical_refused(self) -> None:
        self.reading("HR-A0928M3", "Mona0928M3")
        self.assertEqual(self.live(), 1)
        self.reading("HR-B0928M3", "Omar0928M3")
        self.assertEqual(self.live(), 2)

        _s, _h, body = self.c.post(
            f"/heat/{self.pk('HR-B0928M3')}",
            {
                "form": "correct",
                "wbgt": "28.5",
                "clothing_adjustment": "0",
                "measured_by": "mona0928m3",
                "reason": "Measurer typo0928M3",
                "actor": "Omar0928M3",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("HR-A0928M3", body)
        self.assertEqual(
            self.sql(
                "SELECT measured_by FROM heat_readings WHERE reading_id='HR-B0928M3'"
            ),
            [("Omar0928M3",)],
        )
        self.assertEqual(self.live(), 2)

        self.post_ok(
            f"/heat/{self.pk('HR-B0928M3')}",
            {
                "form": "correct",
                "wbgt": "28.5",
                "clothing_adjustment": "0",
                "measured_by": "Petra0928M3",
                "reason": "Measurer typo0928M3",
                "actor": "Omar0928M3",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT measured_by FROM heat_readings WHERE reading_id='HR-B0928M3'"
            ),
            [("Petra0928M3",)],
        )

        self.post_ok(
            f"/heat/{self.pk('HR-A0928M3')}",
            {
                "form": "withdraw",
                "reason": "Entered twice0928M3",
                "actor": "Mona0928M3",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(), 1)
        self.reading("HR-C0928M3", "Mona0928M3")
        self.assertEqual(self.live(), 2)

        _s, _h, body = self.c.post(
            f"/heat/{self.pk('HR-A0928M3')}",
            {
                "form": "restore",
                "reason": "Was right0928M3",
                "actor": "Mona0928M3",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("HR-C0928M3", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM heat_readings WHERE reading_id='HR-A0928M3'"
            ),
            [(1,)],
        )
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
