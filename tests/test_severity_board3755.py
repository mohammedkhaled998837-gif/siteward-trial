"""Severity board: observations per severity label at a date.

Hand calculation first (README, inspection rounds: severity
labels are the company's own, Part 1904 imposes none, so no
severity scale or ranking is assumed; labels read as recorded),
as of 2027-02-10:
- "=high3755": open 2027-01-25 "<b>Rail3755</b>" site A (age
  16 days), closed 2027-02-01 site B, open 2027-02-05 site A.
  Live 3, open 2, closed 1, closed share 33.33%, sites 2,
  oldest open Rail3755, 16 days.
- "low3755": closed 2027-02-03, open 2027-02-09. Live 2,
  open 1, closed 1, share 50.00%, sites 1.
- "" (not recorded): open 2027-02-08. Live 1, open 1,
  closed 0, share 0.00%.
- "future3755": observed 2027-02-15, after the date, apart.
  Live 0, share undefined.
- "gone3755": withdrawn, apart. Live 0, share undefined.
Totals: labels 5, live 6, open 4, closed 2, closed share
33.33%, withdrawn 1, after as-of 1. CSV header + 5 rows, asof
in every row, formula label escaped. Closing Rail3755 on the
inspection screen moves the board: open 3, closed 3, share
50.00%; "=high3755" open 1, closed 2, share 66.67%.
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


class SeverityBoard3755Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3755", "Site B3755"):
            self.post_ok("/sites", {"name": name, **SITE})
        a = self.round("1", "2027-01-25")
        b = self.round("2", "2027-02-01")
        self.rail = self.obs(a, "2027-01-25", "=high3755", "<b>Rail3755</b>")
        closed = self.obs(b, "2027-02-01", "=high3755", "closed high3755")
        self.post_ok(f"/observations/{closed}/close", {"closure_note": "Fixed3755"})
        self.obs(a, "2027-02-05", "=high3755", "open high3755")
        low_closed = self.obs(a, "2027-02-03", "low3755", "closed low3755")
        self.post_ok(f"/observations/{low_closed}/close", {"closure_note": "Fixed3755"})
        self.obs(a, "2027-02-09", "low3755", "open low3755")
        self.obs(a, "2027-02-08", "", "open blank3755")
        self.obs(a, "2027-02-15", "future3755", "future3755")
        gone = self.obs(a, "2027-02-02", "gone3755", "gone3755")
        self.post_ok(f"/observations/{gone}/withdraw", {"reason": "Wrong3755"})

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
                "inspector": "Nadia3755",
                "area": "Area3755",
                "status": "done",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM inspections").fetchone()
        conn.close()
        return int(row[0])

    def obs(self, inspection_id: int, day: str, severity: str, desc: str) -> int:
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": "Nadia3755",
                "location": "Gate3755",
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

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/severity-board?asof={ASOF}")
        for needle in (
            "Severity board",
            "labels: 5",
            "live: 6",
            "open: 4",
            "closed: 2",
            "closed share: 33.33%",
            "withdrawn: 1",
            "after as-of: 1",
            "=high3755",
            "3 live · 2 open · 1 closed · 2 sites",
            "low3755",
            "2 live · 1 open · 1 closed · 1 sites",
            "not recorded",
            "1 live · 1 open · 0 closed",
            "future3755",
            "gone3755",
            "undefined",
            "&lt;b&gt;Rail3755&lt;/b&gt;",
            "16 days",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>Rail3755</b>", body)

        csv_body = self.get_ok(f"/severity-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_label = {r[1]: r for r in rows[1:]}
        self.assertIn("'=high3755", by_label)
        self.assertEqual(by_label["'=high3755"][2:6], ["3", "2", "1", "33.33%"])
        self.assertEqual(by_label["low3755"][2:6], ["2", "1", "1", "50.00%"])
        self.assertEqual(by_label["future3755"][5], "undefined")

        # Closing the oldest open observation moves the board.
        self.post_ok(f"/observations/{self.rail}/close", {"closure_note": "Fixed3755"})
        body = self.get_ok(f"/severity-board?asof={ASOF}")
        for needle in (
            "open: 3",
            "closed: 3",
            "closed share: 50.00%",
            "3 live · 1 open · 2 closed · 2 sites",
            "66.67%",
        ):
            self.assertIn(needle, body)

    def test_no_asof_and_bad_date(self) -> None:
        body = self.get_ok("/severity-board")
        self.assertIn("Severity board", body)
        self.assertIn("closed share: undefined", body)
        body = self.get_ok("/severity-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/severity-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("labels: 5", body)


if __name__ == "__main__":
    unittest.main()
