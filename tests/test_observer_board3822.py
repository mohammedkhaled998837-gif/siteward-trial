"""Observer board: observations per observer at a date.

Hand calculation first (README, Inspection plan: 1926.20(b)(2)
frequent and regular inspections by designated competent
persons; no observation quota or closure target is prescribed,
so none is assumed and the observer wording is read as
recorded), as of 2027-02-10:
- "=Mona3822 <b>lead</b>": open 2027-01-25 "<b>Rail3822</b>"
  site A (age 16 days), closed 2027-02-01 site B, open
  2027-02-05 site A. Live 3, open 2, closed 1, closed share
  33.33%, sites 2, oldest open Rail3822, 16 days.
- Omar3822: closed 2027-02-03, open 2027-02-09, site A.
  Live 2, open 1, closed 1, share 50.00%, sites 1.
- "" (not recorded): open 2027-02-08. Live 1, open 1,
  closed 0, share 0.00%.
- Sara3822: observed 2027-02-15, after the date, apart.
  Live 0, share undefined.
- Gone3822: withdrawn, apart. Live 0, share undefined.
Totals: observers 5, live 6, open 4, closed 2, closed share
33.33%, withdrawn 1, after as-of 1. CSV header + 5 rows, asof
in every row, formula observer escaped. Closing Rail3822 on
the inspection screen moves the board: open 3, closed 3,
share 50.00%; Mona open 1, closed 2, share 66.67%.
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
MONA = "=Mona3822 <b>lead</b>"


class ObserverBoard3822Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3822", "Site B3822"):
            self.post_ok("/sites", {"name": name, **SITE})
        a = self.round("1", "2027-01-25")
        b = self.round("2", "2027-02-01")
        self.rail = self.obs(a, "2027-01-25", MONA, "<b>Rail3822</b>")
        closed = self.obs(b, "2027-02-01", MONA, "closed mona3822")
        self.post_ok(f"/observations/{closed}/close", {"closure_note": "Fixed3822"})
        self.obs(a, "2027-02-05", MONA, "open mona3822")
        omar_closed = self.obs(a, "2027-02-03", "Omar3822", "closed omar3822")
        self.post_ok(
            f"/observations/{omar_closed}/close", {"closure_note": "Fixed3822"}
        )
        self.obs(a, "2027-02-09", "Omar3822", "open omar3822")
        self.obs(a, "2027-02-08", "", "open blank3822")
        self.obs(a, "2027-02-15", "Sara3822", "future3822")
        gone = self.obs(a, "2027-02-02", "Gone3822", "gone3822")
        self.post_ok(f"/observations/{gone}/withdraw", {"reason": "Wrong3822"})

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
                "inspector": "Nadia3822",
                "area": "Area3822",
                "status": "done",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM inspections").fetchone()
        conn.close()
        return int(row[0])

    def obs(self, inspection_id: int, day: str, observer: str, desc: str) -> int:
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": observer,
                "location": "Gate3822",
                "severity": "high3822",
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
        body = self.get_ok(f"/observer-board?asof={ASOF}")
        for needle in (
            "Observer board",
            "observers: 5",
            "live: 6",
            "open: 4",
            "closed: 2",
            "closed share: 33.33%",
            "withdrawn: 1",
            "after as-of: 1",
            "3 live · 2 open · 1 closed · 2 sites",
            "2 live · 1 open · 1 closed · 1 sites",
            "not recorded",
            "1 live · 1 open · 0 closed",
            "Sara3822",
            "Gone3822",
            "undefined",
            "&lt;b&gt;Rail3822&lt;/b&gt;",
            "&lt;b&gt;lead&lt;/b&gt;",
            "16 days",
            "/observer-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>Rail3822</b>", body)

        csv_body = self.get_ok(f"/observer-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_observer = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Mona3822 <b>lead</b>", by_observer)
        self.assertEqual(
            by_observer["'=Mona3822 <b>lead</b>"][2:6],
            ["3", "2", "1", "33.33%"],
        )
        self.assertEqual(by_observer["Omar3822"][2:6], ["2", "1", "1", "50.00%"])
        self.assertEqual(by_observer["Sara3822"][5], "undefined")

        # Closing the oldest open observation moves the board.
        self.post_ok(f"/observations/{self.rail}/close", {"closure_note": "Fixed3822"})
        body = self.get_ok(f"/observer-board?asof={ASOF}")
        for needle in (
            "open: 3",
            "closed: 3",
            "closed share: 50.00%",
            "3 live · 1 open · 2 closed · 2 sites",
            "66.67%",
        ):
            self.assertIn(needle, body)

    def test_no_asof_and_bad_date(self) -> None:
        body = self.get_ok("/observer-board")
        self.assertIn("Observer board", body)
        self.assertIn("closed share: undefined", body)
        body = self.get_ok("/observer-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/observer-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("observers: 5", body)


if __name__ == "__main__":
    unittest.main()
