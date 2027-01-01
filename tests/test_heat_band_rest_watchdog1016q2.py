"""A heat band must not give less rest at a higher WBGT.

Hand calculation first (today 2027-01-11, site opened 2026-12-01,
unit C):
- B28Q2 at >=28, work 45 / rest 15: accepted, live bands 1.
- B30Q2 at >=30, work 60 / rest 0: rest 0 < 15 at the higher
  threshold, refused naming B28Q2; live 1, no B30Q2 row.
- B26Q2 at >=26, work 15 / rest 45: rest would fall 45 -> 15 as
  WBGT rises 26 -> 28, refused naming B28Q2; live 1.
- Control B30Q2 at >=30, work 30 / rest 30: accepted, live 2.
- Reading RQ2 WBGT 31 + adjustment 0 = effective 31, in B30Q2:
  shown 30 work / 30 rest, never 60/0.
- Withdraw B30Q2 (live 1); B32Q2 at >=32, work 45 / rest 15 stands
  (equal rest to B28Q2; live 2); restoring B30Q2 (rest 30) would
  make rest fall 30 -> 15 at 32, refused naming B32Q2; B30Q2 stays
  withdrawn, live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatBandRestWatchdog1016Q2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1016Q2",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def band(self, band_id: str, at_least: str, work: str, rest: str) -> str:
        return self.post_ok(
            "/heat",
            {
                "form": "band",
                "band_id": band_id,
                "site_id": "1",
                "wbgt_at_least": at_least,
                "unit": "C",
                "work_minutes": work,
                "rest_minutes": rest,
                "action": "Shade and water1016Q2",
            },
        )

    def live_bands(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM heat_bands WHERE withdrawn=0")[0][0])

    def band_action(self, form: str, band_id: str) -> str:
        pk = self.sql("SELECT id FROM heat_bands WHERE band_id=?", (band_id,))[0][0]
        return self.post_ok(
            "/heat",
            {
                "form": form,
                "band_pk": str(pk),
                "reason": "plan table corrected1016Q2",
                "actor": "Mona1016Q2",
                "event_date": "2027-01-11",
            },
        )

    def test_rest_never_falls_as_wbgt_rises(self) -> None:
        self.band("B28Q2", "28", "45", "15")
        self.assertEqual(self.live_bands(), 1)

        body = self.band("B30Q2", "30", "60", "0")
        self.assertIn("B28Q2", body)
        self.assertIn("rest", body)
        self.assertEqual(self.live_bands(), 1)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM heat_bands WHERE band_id='B30Q2'")[0][0],
            0,
        )

        body = self.band("B26Q2", "26", "15", "45")
        self.assertIn("B28Q2", body)
        self.assertEqual(self.live_bands(), 1)

        self.band("B30Q2", "30", "30", "30")
        self.assertEqual(self.live_bands(), 2)

        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "RQ2",
                "site_id": "1",
                "area": "Deck1016Q2",
                "measured_at": "2027-01-11 11:00",
                "wbgt": "31",
                "unit": "C",
                "workload": "heavy1016Q2",
                "clothing_adjustment": "0",
                "measured_by": "Dina1016Q2",
                "notes": "",
            },
        )
        body = self.get_ok("/heat")
        self.assertIn("30 work / 30 rest", body)
        self.assertNotIn("60 work / 0 rest", body)

        self.band_action("band_withdraw", "B30Q2")
        self.assertEqual(self.live_bands(), 1)
        self.band("B32Q2", "32", "45", "15")
        self.assertEqual(self.live_bands(), 2)

        body = self.band_action("band_restore", "B30Q2")
        self.assertIn("B32Q2", body)
        self.assertEqual(self.live_bands(), 2)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM heat_bands WHERE band_id='B30Q2'")[0][0],
            1,
        )
