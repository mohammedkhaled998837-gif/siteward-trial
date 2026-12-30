"""Measurer board: WBGT readings per measurer at a moment.

Hand calculation first (README, Heat readings: OSHA heat
guidance is guidance, not a federal heat standard setting a
WBGT limit or work/rest minutes,
https://www.osha.gov/heat-exposure/water-rest-shade; bands
stay as entered from the site heat plan; no measurer quota
assumed), as of 2027-08-10 12:00. Bands: site A C 28 -> 45/15
and C 30 -> 30/30; site B C 28 -> 45/15.
- =Mona3887 <b>lead</b>: H-M1 A Deck 09:00 27+0=27 below,
  H-M2 A Deck 11:00 29+1=30 in the 30 band (latest, 60
  minutes before, highest effective 30 C), H-M3 B Yard 10:00
  withdrawn, H-M4 A 13:00 after. Live 2, in a band 1, below
  1, share 50.00%, sites 1, areas 1, withdrawn 1.
- Omar3887: H-O1 B Yard 08:00 28.5+0=28.5 in a band,
  H-O2 A Roof 10:30 26+0=26 below (latest). Live 2, in a
  band 1, below 1, share 50.00%, sites 2, areas 2, highest
  effective 28.5 C.
- Sara3887: H-S1 A Deck 13:30 only, after. Live 0, share
  undefined, no live reading by then.
Totals: measurers 3, live 4, in a band 2, below 2, in-band
share 50.00%, withdrawn 1, measured after as-of 2. CSV
header + 3 rows, as_of in every row, formula measurer
escaped. Recording Sara3887 H-S2 B Yard 11:45 29+0=29 in a
band on the heat screen moves the board: live 5, in a band
3, share 60.00%, Sara3887 100.00%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_heat_board3565 import SITE
from tests.test_import_form_bugs import Client

AS_OF = "2027-08-10 12:00"
MONA = "=Mona3887 <b>lead</b>"


class MeasurerBoard3887Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 8, 10)))
        for name in ("Site A3887", "Site B3887"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.band("HB-A1-3887", "1", "28", "45", "15")
        self.band("HB-A2-3887", "1", "30", "30", "30")
        self.band("HB-B1-3887", "2", "28", "45", "15")
        self.reading("H-M1-3887", "1", "Deck3887", "2027-08-10 09:00", "27", "0", MONA)
        self.reading("H-M2-3887", "1", "Deck3887", "2027-08-10 11:00", "29", "1", MONA)
        self.reading("H-M3-3887", "2", "Yard3887", "2027-08-10 10:00", "31", "0", MONA)
        self.reading("H-M4-3887", "1", "Deck3887", "2027-08-10 13:00", "33", "0", MONA)
        self.reading(
            "H-O1-3887", "2", "Yard3887", "2027-08-10 08:00", "28.5", "0", "Omar3887"
        )
        self.reading(
            "H-O2-3887", "1", "Roof3887", "2027-08-10 10:30", "26", "0", "Omar3887"
        )
        self.reading(
            "H-S1-3887", "1", "Deck3887", "2027-08-10 13:30", "32", "0", "Sara3887"
        )
        self.post_ok(
            f"/heat/{self.pk('H-M3-3887')}",
            {
                "form": "withdraw",
                "reason": "Wrong meter3887",
                "actor": "Lead3887",
                "event_date": "2027-08-10",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def band(
        self, band_id: str, site_id: str, threshold: str, work: str, rest: str
    ) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "band",
                "band_id": band_id,
                "site_id": site_id,
                "wbgt_at_least": threshold,
                "unit": "C",
                "work_minutes": work,
                "rest_minutes": rest,
                "action": "Shade and water3887",
            },
        )

    def reading(
        self,
        reading_id: str,
        site_id: str,
        area: str,
        measured: str,
        wbgt: str,
        adj: str,
        by: str,
    ) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": site_id,
                "area": area,
                "measured_at": measured,
                "wbgt": wbgt,
                "unit": "C",
                "workload": "heavy3887",
                "clothing_adjustment": adj,
                "measured_by": by,
                "notes": "",
            },
        )

    def pk(self, reading_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM heat_readings WHERE reading_id=?", (reading_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def board(self, query: str = f"?as_of={quote(AS_OF)}") -> str:
        return self.get_ok(f"/measurer-board{query}")

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Measurer board",
            "measurers: 3",
            "live: 4",
            "in a band: 2",
            "below the lowest band or no band entered: 2",
            "in-band share: 50.00%",
            "withdrawn: 1",
            "measured after as-of: 2",
            "&lt;b&gt;lead&lt;/b&gt;",
            "H-M2-3887",
            "60 minutes",
            "highest effective WBGT 30 C",
            "28.5",
            "undefined",
            "no live reading by then",
            f"/measurer-board.csv?as_of={quote(AS_OF)}",
        ):
            self.assertIn(needle, body)
        rows = list(
            csv.reader(
                io.StringIO(self.get_ok(f"/measurer-board.csv?as_of={quote(AS_OF)}"))
            )
        )
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == AS_OF for r in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Mona3887 <b>lead</b>", flat)
        self.assertIn("50.00%", flat)
        self.assertIn("undefined", flat)
        self.reading(
            "H-S2-3887", "2", "Yard3887", "2027-08-10 11:45", "29", "0", "Sara3887"
        )
        moved = self.board()
        self.assertIn("live: 5", moved)
        self.assertIn("in a band: 3", moved)
        self.assertIn("in-band share: 60.00%", moved)
        self.assertIn("100.00%", moved)

    def test_no_as_of_and_bad_as_of(self) -> None:
        body = self.board("")
        self.assertIn("no moment is assumed", body)
        self.assertIn("in-band share: undefined", body)
        bad = self.board("?as_of=not-a-moment")
        self.assertIn("not-a-moment", bad)
        self.assertNotIn("live:", bad)
        _status, _h, text = self.c.request("GET", "/measurer-board.csv")
        self.assertIn("as_of is empty", text)


if __name__ == "__main__":
    unittest.main()
