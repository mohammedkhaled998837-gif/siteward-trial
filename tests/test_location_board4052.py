"""Location board: observations per location at a date.

Hand calculation first (README, Inspection plan: 1926.20(b)(2)
frequent and regular inspections by designated competent
persons; no observation quota, closure target, or location
quota is prescribed, so none is assumed and the location
wording is read as recorded), as of 2027-02-10:
- "=Gate4052 <b>north</b>": open 2027-01-25 "<b>Rail4052</b>"
  site A observer Mona4052 severity high4052 (age 16 days),
  closed 2027-02-01 site B Omar4052 low4052, open 2027-02-05
  site A Mona4052 high4052. Live 3, open 2, closed 1, closed
  share 33.33%, sites 2, observers 2, severities 2, oldest
  open Rail4052 16 days, latest live 2027-02-05, 5 days
  before.
- Yard4052: closed 2027-02-03, open 2027-02-09, site A.
  Live 2, open 1, closed 1, share 50.00%, sites 1.
- "" (not recorded): open 2027-02-08. Live 1, open 1,
  closed 0, share 0.00%.
- Future4052: observed 2027-02-15, after the date, apart.
  Live 0, share undefined.
- Gone4052: withdrawn, apart. Live 0, share undefined.
Totals: locations 5, live 6, open 4, closed 2, closed share
33.33%, withdrawn 1, after as-of 1. CSV header + 5 rows, asof
in every row, formula location escaped. Closing Rail4052 on
the inspection screen moves the board: open 3, closed 3,
share 50.00%; Gate4052 open 1, closed 2, share 66.67%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
GATE = "=Gate4052 <b>north</b>"


class LocationBoard4052Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A4052", "Site B4052"):
            self.post_ok("/sites", {"name": name, **SITE})
        a = self.round("1", "2027-01-25")
        b = self.round("2", "2027-02-01")
        self.rail = self.obs(
            a, "2027-01-25", GATE, "Mona4052", "high4052", "<b>Rail4052</b>"
        )
        closed = self.obs(
            b, "2027-02-01", GATE, "Omar4052", "low4052", "closed gate4052"
        )
        self.post_ok(f"/observations/{closed}/close", {"closure_note": "Fixed4052"})
        self.obs(a, "2027-02-05", GATE, "Mona4052", "high4052", "latest gate4052")
        yard_closed = self.obs(
            a, "2027-02-03", "Yard4052", "Omar4052", "low4052", "closed yard4052"
        )
        self.post_ok(
            f"/observations/{yard_closed}/close", {"closure_note": "Fixed4052"}
        )
        self.obs(a, "2027-02-09", "Yard4052", "Mona4052", "high4052", "open yard4052")
        self.obs(a, "2027-02-08", "", "Mona4052", "low4052", "open blank4052")
        self.obs(a, "2027-02-15", "Future4052", "Sara4052", "low4052", "future4052")
        gone = self.obs(a, "2027-02-02", "Gone4052", "Gone4052", "low4052", "gone4052")
        self.post_ok(f"/observations/{gone}/withdraw", {"reason": "Wrong4052"})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def round(self, site_id: str, day: str) -> int:
        self.post_ok(
            "/inspections",
            {
                "site_id": site_id,
                "inspection_date": day,
                "inspector": "Nadia4052",
                "area": "Area4052",
                "status": "done",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM inspections").fetchone()
        conn.close()
        return int(row[0])

    def obs(
        self,
        inspection_id: int,
        day: str,
        location: str,
        observer: str,
        severity: str,
        desc: str,
    ) -> int:
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": observer,
                "location": location,
                "severity": severity,
                "description": desc,
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM observations").fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/location-board?asof={ASOF}")
        for needle in (
            "Location board",
            "locations: 5",
            "live: 6",
            "open: 4",
            "closed: 2",
            "closed share: 33.33%",
            "withdrawn: 1",
            "after as-of: 1",
            "3 live · 2 open · 1 closed · 2 sites · 2 observers · 2 severities",
            "2 live · 1 open · 1 closed · 1 sites",
            "not recorded",
            "1 live · 1 open · 0 closed",
            "Future4052",
            "Gone4052",
            "undefined",
            "&lt;b&gt;Rail4052&lt;/b&gt;",
            "&lt;b&gt;north&lt;/b&gt;",
            "16 days",
            "latest gate4052",
            "5 days before",
            "/location-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>Rail4052</b>", body)

        csv_body = self.get_ok(f"/location-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_location = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Gate4052 <b>north</b>", by_location)
        self.assertEqual(
            by_location["'=Gate4052 <b>north</b>"][2:9],
            ["3", "2", "1", "33.33%", "2", "2", "2"],
        )
        self.assertEqual(by_location["Yard4052"][2:6], ["2", "1", "1", "50.00%"])
        self.assertEqual(by_location["Future4052"][5], "undefined")

        # Closing the oldest open observation moves the board.
        self.post_ok(f"/observations/{self.rail}/close", {"closure_note": "Fixed4052"})
        body = self.get_ok(f"/location-board?asof={ASOF}")
        for needle in (
            "open: 3",
            "closed: 3",
            "closed share: 50.00%",
            "3 live · 1 open · 2 closed · 2 sites",
            "66.67%",
        ):
            self.assertIn(needle, body)

    def test_no_asof_and_bad_date(self) -> None:
        body = self.get_ok("/location-board")
        self.assertIn("Location board", body)
        self.assertIn("closed share: undefined", body)
        body = self.get_ok("/location-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/location-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("locations: 5", body)


if __name__ == "__main__":
    unittest.main()
