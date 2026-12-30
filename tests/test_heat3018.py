"""Heat WBGT readings and manager-entered work/rest bands.

Hand calculation first (today 2027-07-11):
- Bands site 1, unit C: B1 at>=28 -> 45 work / 15 rest;
  B2 at>=30 -> 30/30; B3 at>=32 -> 15/45.
- H-1 WBGT 29.5 + clothing adjustment 0.5 = effective 30.0
  -> B2 (at threshold), 30 work / 30 rest.
- H-2 WBGT 27.0 + 0 = 27.0 -> below the lowest band entered.
- H-3 WBGT 32.4 + 0 = 32.4 -> B3, 15/45.
- Live 3, in a band 2, below lowest 1.
- Correct H-2 WBGT 27.0 -> 28.0 -> B1 45/15; in band 3,
  below lowest 0. Withdraw/restore H-3.
- Export header + 3 rows.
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


class Heat3018Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site3018",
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

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def band(self, **over: str) -> None:
        fields = {
            "form": "band",
            "band_id": "B1",
            "site_id": "1",
            "wbgt_at_least": "28",
            "unit": "C",
            "work_minutes": "45",
            "rest_minutes": "15",
            "action": "Shade and water3018",
        }
        fields.update(over)
        self.post_ok("/heat", fields)

    def reading(self, **over: str) -> None:
        fields = {
            "form": "reading",
            "reading_id": "H-1",
            "site_id": "1",
            "area": "Deck3018",
            "measured_at": "2027-07-11 11:00",
            "wbgt": "29.5",
            "unit": "C",
            "workload": "heavy3018",
            "clothing_adjustment": "0.5",
            "measured_by": "Dina3018",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/heat", fields)

    def pk(self, reading_id: str) -> int:
        return int(
            self.sql("SELECT id FROM heat_readings WHERE reading_id=?", (reading_id,))[
                0
            ][0]
        )

    def test_bands_readings_correct_export(self) -> None:
        self.band()
        self.band(
            band_id="B2", wbgt_at_least="30", work_minutes="30", rest_minutes="30"
        )
        self.band(
            band_id="B3", wbgt_at_least="32", work_minutes="15", rest_minutes="45"
        )
        self.reading()
        self.reading(reading_id="H-2", wbgt="27.0", clothing_adjustment="0")
        self.reading(reading_id="H-3", wbgt="32.4", clothing_adjustment="0")
        body = self.get_ok("/heat")
        self.assertIn("Heat readings: 3", body)
        self.assertIn("in a band: 2", body)
        self.assertIn("below the lowest band entered: 1", body)
        self.assertIn("effective WBGT 30.0", body)
        self.assertIn("30 work / 30 rest", body)
        self.assertIn("15 work / 45 rest", body)
        self.assertIn("no federal heat standard", body)

        # Refusals by name, nothing stored.
        for fields, needle in (
            (
                {"form": "reading", "reading_id": "h-1"},
                "already recorded",
            ),
            ({"form": "reading", "reading_id": "H-9", "wbgt": ""}, "wbgt is empty"),
            (
                {"form": "reading", "reading_id": "H-9", "clothing_adjustment": ""},
                "clothing_adjustment is empty",
            ),
            ({"form": "reading", "reading_id": "H-9", "unit": "K"}, "unit"),
            (
                {"form": "reading", "reading_id": "H-9", "site_id": "99"},
                "not a recorded site",
            ),
            (
                {"form": "band", "band_id": "B9", "wbgt_at_least": "30"},
                "already has a live band",
            ),
            (
                {
                    "form": "band",
                    "band_id": "B9",
                    "wbgt_at_least": "34",
                    "work_minutes": "40",
                    "rest_minutes": "15",
                },
                "add to 60",
            ),
            (
                {"form": "band", "band_id": "b1", "wbgt_at_least": "34"},
                "already recorded",
            ),
        ):
            base = {
                "form": "reading",
                "reading_id": "H-9",
                "site_id": "1",
                "area": "Deck3018",
                "measured_at": "2027-07-11 12:00",
                "wbgt": "29",
                "unit": "C",
                "workload": "heavy3018",
                "clothing_adjustment": "0",
                "measured_by": "Dina3018",
                "notes": "",
                "band_id": "B9",
                "wbgt_at_least": "34",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade3018",
            }
            base.update(fields)
            _s, _h, resp = self.c.post("/heat", base)
            self.assertIn(needle, resp, fields)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM heat_readings"), [(3,)])
            self.assertEqual(self.sql("SELECT COUNT(*) FROM heat_bands"), [(3,)])

        # Correct H-2: 28.0 -> B1 45/15.
        self.post_ok(
            f"/heat/{self.pk('H-2')}",
            {
                "form": "correct",
                "wbgt": "28.0",
                "clothing_adjustment": "0",
                "reason": "Meter re-read3018",
                "actor": "Dina3018",
                "event_date": "2027-07-11",
            },
        )
        detail = self.get_ok(f"/heat/{self.pk('H-2')}")
        self.assertIn("45 work / 15 rest", detail)
        self.assertIn("27.0 -&gt; 28.0", detail)
        body = self.get_ok("/heat")
        self.assertIn("in a band: 3", body)
        self.assertIn("below the lowest band entered: 0", body)

        # Withdraw and restore H-3; counts follow.
        self.post_ok(
            f"/heat/{self.pk('H-3')}",
            {
                "form": "withdraw",
                "reason": "Wrong deck3018",
                "actor": "Dina3018",
                "event_date": "2027-07-11",
            },
        )
        self.assertIn("Heat readings: 2", self.get_ok("/heat"))
        self.post_ok(
            f"/heat/{self.pk('H-3')}",
            {
                "form": "restore",
                "reason": "Right deck3018",
                "actor": "Dina3018",
                "event_date": "2027-07-11",
            },
        )
        self.assertIn("Heat readings: 3", self.get_ok("/heat"))

        rows = list(csv.reader(io.StringIO(self.get_ok("/heat.csv"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "reading_id")
        by_id = {r[0]: r for r in rows[1:]}
        self.assertIn("B2", by_id["H-1"])
        self.assertIn("30", by_id["H-1"])
        self.assertIn("B1", by_id["H-2"])
        self.assertIn("B3", by_id["H-3"])


if __name__ == "__main__":
    unittest.main()
