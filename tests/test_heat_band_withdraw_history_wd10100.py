"""Heat band withdraw/restore history stays named (wd10100).

Hand calculation first (today 2027-07-11):
- Band B10100 site 1 unit C, WBGT >= 28 -> 45 work / 15 rest.
- Reading H-10100 WBGT 29.5 + clothing adjustment 0.5 =
  effective 30.0, so in a band 1, below lowest 0,
  schedule bands 1.
- Withdraw B10100 "entered twice10100" by Mona10100 on
  2027-07-10: schedule bands 0, below lowest 1, screen names
  the withdraw reason, actor and date.
- Restore "plan confirmed10100" by Omar10100 on 2027-07-11:
  schedule bands 1, in a band 1, both events stay named.
- Withdraw again "wrong plan10100" by Layla10100: schedule
  bands 0, all three events stay named.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatBandWithdrawHistoryWd10100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site10100",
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
                "band_id": "B10100",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water10100",
            },
        )
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "H-10100",
                "site_id": "1",
                "area": "Deck10100",
                "measured_at": "2027-07-11 11:00",
                "wbgt": "29.5",
                "unit": "C",
                "workload": "heavy10100",
                "clothing_adjustment": "0.5",
                "measured_by": "Dina10100",
                "notes": "",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def band_action(self, form: str, reason: str, actor: str, day: str) -> None:
        pk = self.sql("SELECT id FROM heat_bands WHERE band_id='B10100'")[0][0]
        self.post_ok(
            "/heat",
            {
                "form": form,
                "band_pk": str(pk),
                "reason": reason,
                "actor": actor,
                "event_date": day,
            },
        )

    def test_band_withdraw_restore_history_stays_named(self) -> None:
        body = self.get_ok("/heat")
        self.assertIn("schedule bands: 1", body)
        self.assertIn("in a band: 1", body)
        self.assertIn("below the lowest band entered: 0", body)
        self.assertIn("45 work / 15 rest", body)

        self.band_action(
            "band_withdraw", "entered twice10100", "Mona10100", "2027-07-10"
        )
        body = self.get_ok("/heat")
        self.assertIn("schedule bands: 0", body)
        self.assertIn("below the lowest band entered: 1", body)
        self.assertIn("entered twice10100", body)
        self.assertIn("Mona10100", body)
        self.assertIn("2027-07-10", body)

        self.band_action(
            "band_restore", "plan confirmed10100", "Omar10100", "2027-07-11"
        )
        body = self.get_ok("/heat")
        self.assertIn("schedule bands: 1", body)
        self.assertIn("in a band: 1", body)
        self.assertIn("entered twice10100", body)
        self.assertIn("Mona10100", body)
        self.assertIn("plan confirmed10100", body)
        self.assertIn("Omar10100", body)

        self.band_action("band_withdraw", "wrong plan10100", "Layla10100", "2027-07-11")
        body = self.get_ok("/heat")
        self.assertIn("schedule bands: 0", body)
        for needle in (
            "entered twice10100",
            "plan confirmed10100",
            "wrong plan10100",
            "Mona10100",
            "Omar10100",
            "Layla10100",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
