"""Future event_date on heat/exposure withdraw doors is refused.

Hand calculation first (today 2027-07-11):
- Site Alpha0912K6 opened 2026-12-01.
- Band B0912K6 WBGT >= 28 C, 45 work / 15 rest: live bands 1.
- Reading H-0912K6 2027-07-11 11:00, WBGT 29.5 + clothing 0.5 =
  effective 30.0: live readings 1.
- Sample EX-0912K6 sampled 2027-07-10, measured 62, limit 50:
  live samples 1.
- Withdraw each with event_date 2027-07-12 (one day after today):
  refused naming 2027-07-12 and today 2027-07-11; live counts stay
  1, 1, 1.
- Controls with event_date 2027-07-11 (today itself): each withdraw
  stands; live counts 0, 0, 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FutureEventDateWatchdog0912K6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0912K6",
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
        self.post_ok(
            "/heat",
            {
                "form": "band",
                "band_id": "B0912K6",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water0912K6",
            },
        )
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "H-0912K6",
                "site_id": "1",
                "area": "Deck0912K6",
                "measured_at": "2027-07-11 11:00",
                "wbgt": "29.5",
                "unit": "C",
                "workload": "heavy0912K6",
                "clothing_adjustment": "0.5",
                "measured_by": "Dina0912K6",
                "notes": "",
            },
        )
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-0912K6",
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay0912K6",
                "sampled_date": "2027-07-10",
                "sampled_by": "Lab0912K6",
                "worker_or_area": "Saw operator0912K6",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "entered limit0912K6",
                "averaging_period": "8-hour TWA",
                "notes": "",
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

    def live(self) -> tuple[Any, Any, Any]:
        return (
            self.sql("SELECT COUNT(*) FROM heat_bands WHERE withdrawn=0")[0][0],
            self.sql("SELECT COUNT(*) FROM heat_readings WHERE withdrawn=0")[0][0],
            self.sql("SELECT COUNT(*) FROM exposure_samples WHERE withdrawn=0")[0][0],
        )

    def withdraw_all(self, day: str) -> list[tuple[str, str]]:
        band_pk = self.sql("SELECT id FROM heat_bands WHERE band_id='B0912K6'")[0][0]
        reading_pk = self.sql(
            "SELECT id FROM heat_readings WHERE reading_id='H-0912K6'"
        )[0][0]
        sample_pk = self.sql(
            "SELECT id FROM exposure_samples WHERE sample_id='EX-0912K6'"
        )[0][0]
        out = []
        for path, fields in (
            (
                "/heat",
                {
                    "form": "band_withdraw",
                    "band_pk": str(band_pk),
                    "reason": "entered twice0912K6",
                    "actor": "Mona0912K6",
                    "event_date": day,
                },
            ),
            (
                f"/heat/{reading_pk}",
                {
                    "form": "withdraw",
                    "reason": "wrong deck0912K6",
                    "actor": "Mona0912K6",
                    "event_date": day,
                },
            ),
            (
                f"/exposure/{sample_pk}",
                {
                    "form": "withdraw",
                    "reason": "wrong lab0912K6",
                    "actor": "Mona0912K6",
                    "event_date": day,
                },
            ),
        ):
            status, _h, body = self.c.post(path, fields)
            out.append((str(status), str(body)))
        return out

    def test_future_event_date_refused_today_stands(self) -> None:
        self.assertEqual(self.live(), (1, 1, 1))
        for status, body in self.withdraw_all("2027-07-12"):
            self.assertFalse(status.startswith("303"), (status, body[-400:]))
            self.assertIn("2027-07-12", body)
            self.assertIn("2027-07-11", body)
        self.assertEqual(self.live(), (1, 1, 1))

        for status, body in self.withdraw_all("2027-07-11"):
            self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.live(), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
