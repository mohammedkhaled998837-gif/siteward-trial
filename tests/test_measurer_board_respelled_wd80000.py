"""Measurer board: a respelled measurer is one row, counts stand.

Hand calculation first (today 2027-01-11, board as of
2027-01-11 12:00, readings recorded on the heat screen, one
site, band C 28 -> 45/15):
- H-80000 measured by "Mona 80000", Deck80000, 09:00,
  27+0=27: below the band.
- H-80001 measured by "mona  80000" (lowercase, double space --
  the same measurer respelled), Deck80000, 11:00, 29+1=30:
  in the band, latest, 60 minutes before, highest effective
  30 C.
- H-80002 measured by Omar80000, Roof80000, 08:00, 28.5+0:
  in the band.
Board: measurers 2 (not 3), live 3, in a band 2, below 1,
in-band share 66.67%, withdrawn 0, measured after as-of 0.
Mona's row: 2 live, 1 in a band, 1 below, share 50.00%,
sites 1, areas 1, highest effective WBGT 30 C (H-80001),
latest live H-80001 60 minutes before. CSV header + 2 rows,
measurer "Mona 80000" once, live sums to 3.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

AS_OF = "2027-01-11 12:00"


class MeasurerBoardRespelledWd80000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site80000",
                "street_address": "9 Gale Way",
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
                "band_id": "HB-80000",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water80000",
            },
        )
        self.reading(
            "H-80000", "Deck80000", "2027-01-11 09:00", "27", "0", "Mona 80000"
        )
        self.reading(
            "H-80001", "Deck80000", "2027-01-11 11:00", "29", "1", "mona  80000"
        )
        self.reading(
            "H-80002", "Roof80000", "2027-01-11 08:00", "28.5", "0", "Omar80000"
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def reading(
        self, reading_id: str, area: str, measured: str, wbgt: str, adj: str, by: str
    ) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": "1",
                "area": area,
                "measured_at": measured,
                "wbgt": wbgt,
                "unit": "C",
                "workload": "heavy80000",
                "clothing_adjustment": adj,
                "measured_by": by,
                "notes": "",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def test_respelled_measurer_counts_once(self) -> None:
        body = self.get_ok(f"/measurer-board?as_of={quote(AS_OF)}")
        for needle in (
            "measurers: 2",
            "live: 3",
            "in a band: 2",
            "below the lowest band or no band entered: 1",
            "in-band share: 66.67%",
            "withdrawn: 0",
            "measured after as-of: 0",
            "Mona 80000",
            "50.00%",
            "highest effective WBGT 30 C (H-80001)",
            "H-80001",
            "60 minutes",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  80000", body)
        rows = list(
            csv.reader(
                io.StringIO(self.get_ok(f"/measurer-board.csv?as_of={quote(AS_OF)}"))
            )
        )
        self.assertEqual(len(rows), 3)
        header, data = rows[0], rows[1:]
        names = [row[header.index("measurer")] for row in data]
        self.assertEqual(names.count("Mona 80000"), 1)
        self.assertEqual(sum(int(row[header.index("live")]) for row in data), 3)
        mona = data[names.index("Mona 80000")]
        self.assertEqual(mona[header.index("live")], "2")
        self.assertEqual(mona[header.index("in_band")], "1")
        self.assertEqual(mona[header.index("below_or_no_band")], "1")
