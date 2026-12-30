"""Heat board: live WBGT readings per site at an entered moment.

Hand calculation first (OSHA heat guidance is guidance, not a
federal heat standard setting a WBGT limit or work/rest minutes,
https://www.osha.gov/heat-exposure/water-rest-shade; bands stay
as entered from the site heat plan), as of 2027-08-10 12:00:
- Site A3565: bands C 28 -> 45/15 and C 30 -> 30/30.
  H-A1 09:00 WBGT 27 + 0 = 27, below the lowest band.
  H-A2 11:00 WBGT 29 + 1 = 30, in the 30 band (30/30), latest.
  H-A3 10:00 withdrawn, counted apart. H-A4 13:00 is after the
  moment and enters no count. Live 2, in a band 1, below 1,
  in-band share 1/2 = 50.00%, withdrawn 1.
- Site B3565: band C 28 -> 45/15. H-B1 08:00 28.5 + 0 = 28.5,
  in a band. Live 1, share 100.00%, latest effective 28.5 C.
- Site C3565: no reading, live 0, share undefined.
- Site =D3565: H-D1 10:00 32 + 0 = 32 but no band entered for
  the site, so below/no band. Live 1, in a band 0, share 0.00%.
Totals: sites 4, live 4, in a band 2, below the lowest band or
no band entered 2, in-band share 2/4 = 50.00%, withdrawn 1,
measured after as-of 1.
CSV: header + 4 rows, as_of in every row, formula site escaped.
Recording H-A5 at 11:45 (WBGT 27 + 0 = 27, below) on the heat
screen moves the board: A live 3, in a band 1, share 33.33%,
latest H-A5 below; totals live 5, in a band 2, share 40.00%.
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
from tests.test_import_form_bugs import Client

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
AS_OF = "2027-08-10 12:00"


class HeatBoard3565Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 8, 10)))
        for name in ("Site A3565", "Site B3565", "Site C3565", "=D3565"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.band("HB-A1-3565", "1", "28", "45", "15")
        self.band("HB-A2-3565", "1", "30", "30", "30")
        self.band("HB-B1-3565", "2", "28", "45", "15")
        self.reading("H-A1-3565", "1", "2027-08-10 09:00", "27", "0")
        self.reading("H-A2-3565", "1", "2027-08-10 11:00", "29", "1")
        self.reading("H-A3-3565", "1", "2027-08-10 10:00", "31", "0")
        self.reading("H-A4-3565", "1", "2027-08-10 13:00", "33", "0")
        self.reading("H-B1-3565", "2", "2027-08-10 08:00", "28.5", "0")
        self.reading("H-D1-3565", "4", "2027-08-10 10:00", "32", "0")
        self.post_ok(
            f"/heat/{self.pk('H-A3-3565')}",
            {
                "form": "withdraw",
                "reason": "Wrong meter3565",
                "actor": "Dina3565",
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
                "action": "Shade and water3565",
            },
        )

    def reading(
        self, reading_id: str, site_id: str, measured: str, wbgt: str, adj: str
    ) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": site_id,
                "area": "Deck3565",
                "measured_at": measured,
                "wbgt": wbgt,
                "unit": "C",
                "workload": "heavy3565",
                "clothing_adjustment": adj,
                "measured_by": "Dina3565",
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

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/heat-board?as_of={quote(AS_OF)}")
        self.assertIn("Heat board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("live: 4", body)
        self.assertIn("in a band: 2", body)
        self.assertIn("below the lowest band or no band entered: 2", body)
        self.assertIn("in-band share: 50.00%", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("measured after as-of: 1", body)
        self.assertIn("H-A2-3565", body)
        self.assertIn("effective WBGT 30 C", body)
        self.assertIn("30 work / 30 rest", body)
        self.assertIn("28.5", body)
        self.assertIn("100.00%", body)
        self.assertIn("0.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3565", body)
        self.assertIn("no live reading", body)

        rows = list(
            csv.reader(
                io.StringIO(self.get_ok(f"/heat-board.csv?as_of={quote(AS_OF)}"))
            )
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == AS_OF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3565", flat)
        self.assertIn("50.00%", flat)
        self.assertIn("undefined", flat)
        self.assertIn("H-A2-3565", flat)

        self.reading("H-A5-3565", "1", "2027-08-10 11:45", "27", "0")
        body = self.get_ok(f"/heat-board?as_of={quote(AS_OF)}")
        self.assertIn("live: 5", body)
        self.assertIn("in a band: 2", body)
        self.assertIn("in-band share: 40.00%", body)
        self.assertIn("33.33%", body)
        self.assertIn("H-A5-3565", body)

    def test_no_as_of_and_bad_as_of(self) -> None:
        body = self.get_ok("/heat-board")
        self.assertIn("Enter the as-of moment", body)
        self.assertNotIn("in a band: 2", body)
        self.assertNotIn("100.00%", body)
        self.assertIn("undefined", body)
        body = self.get_ok("/heat-board.csv")
        self.assertIn("as_of is empty", body)
        body = self.get_ok("/heat-board?as_of=not-a-moment")
        self.assertIn("not-a-moment", body)
        self.assertIn("No counts are shown", body)
