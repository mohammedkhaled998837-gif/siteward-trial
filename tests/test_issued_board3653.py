"""Issued-reports board: report kinds at an entered date.

Hand calculation first (issued reports are frozen; a period is
superseded only by a new version with a written reason, and a
withdrawn version keeps its reason — README, Month-end), all
issued 2027-04-10, read as of 2027-04-10:
- monthly: Jan v1, Feb v1, Mar v1 issued; Jan re-issued as v2
  (v1 superseded); Feb withdrawn. Issued 4, standing 2
  (Jan v2, Mar v1), superseded 1, withdrawn 1, standing share
  2/4 = 50.00%, latest standing period 2027-03-01 to
  2027-03-31 version 1.
- quarterly: Q1 2027 issued once. Issued 1, standing 1,
  share 100.00%.
- annual: none issued, share undefined.
- owner: none issued, share undefined.
Totals: kinds 4, issued 5, standing 3, superseded 1,
withdrawn 1, standing share 3/5 = 60.00%, issued after
as-of 0. As of 2027-04-09 nothing was issued yet: issued 0,
after as-of 5, share undefined. CSV header + 4 rows, asof in
every row, formula issuer escaped. Withdrawing March on the
issued-report screen moves the board: monthly standing 1,
totals standing 2, standing share 40.00%.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ASOF = "2027-04-10"


class IssuedBoard3653Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3653 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "=Mgr3653 <b>x</b>",
                "safety_manager_since": "2027-01-04",
            },
        )
        for start, end in (
            ("2027-01-01", "2027-01-31"),
            ("2027-02-01", "2027-02-28"),
            ("2027-03-01", "2027-03-31"),
        ):
            self.post_ok("/reports/issue", {"start": start, "end": end, "reason": ""})
        self.post_ok(
            "/reports/quarter/issue",
            {"year": "2027", "quarter": "1", "reason": ""},
        )
        self.post_ok(
            "/reports/issue",
            {
                "start": "2027-01-01",
                "end": "2027-01-31",
                "reason": "Corrected3653",
            },
        )
        self.post_ok("/reports/issued/2/withdraw", {"reason": "Wrong3653"})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/issued-board?asof={ASOF}")
        for needle in (
            "Issued-reports board",
            "kinds: 4",
            "issued: 5",
            "standing: 3",
            "superseded: 1",
            "withdrawn: 1",
            "standing share: 60.00%",
            "issued after as-of: 0",
            "monthly",
            "quarterly",
            "annual",
            "owner",
            "50.00%",
            "100.00%",
            "undefined",
            "2027-03-01 to 2027-03-31",
            "&lt;b&gt;x&lt;/b&gt;",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/issued-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mgr3653", text)
        monthly = next(r for r in rows[1:] if r[1] == "monthly")
        self.assertEqual(monthly[2:6], ["4", "2", "1", "1"])
        self.post_ok("/reports/issued/3/withdraw", {"reason": "Late3653"})
        moved = self.get_ok(f"/issued-board?asof={ASOF}")
        self.assertIn("standing: 2", moved)
        self.assertIn("standing share: 40.00%", moved)

    def test_no_asof_bad_asof_and_before_issue(self) -> None:
        body = self.get_ok("/issued-board")
        self.assertIn("issued: 5", body)
        self.assertIn("undefined", body)
        before = self.get_ok("/issued-board?asof=2027-04-09")
        self.assertIn("issued: 0", before)
        self.assertIn("issued after as-of: 5", before)
        bad = self.get_ok("/issued-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("standing share:", bad)
        refused = self.get_ok("/issued-board.csv")
        self.assertIn("asof is empty", refused)


if __name__ == "__main__":
    unittest.main()
