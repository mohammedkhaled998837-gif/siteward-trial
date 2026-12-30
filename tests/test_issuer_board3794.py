"""Issuer board: issued reports per issuer as recorded.

Hand calculation first (README, Month-end: issue freezes the
report under the safety manager's name; a correction is a new
version beside the frozen one only with a written reason; no
issuer quota or deadline is assumed; withdrawn is the flag as
now recorded, no withdrawal date stored):
- 2027-04-10, manager "=Mona3794 <x>": monthly Jan v1 (id 1),
  Feb v1 (id 2), Mar v1 (id 3), then quarterly Q1 v1 (id 4;
  a quarter issues only after its months).
- Handover to Omar3794 effective 2027-04-11; 2027-04-12 he
  re-issues monthly Jan as v2 with a reason (id 5, supersedes
  id 1). Feb (id 2) withdrawn.
- Handover to Sara3794 effective 2027-04-19; 2027-04-20 she
  issues monthly Apr v1 (id 6).
Read as of 2027-04-15: issuers 3, issued 5, standing 3 (Mar,
Q1, Jan v2), superseded 1, withdrawn 1, standing share
3/5 = 60.00%, issued after as-of 1.
=Mona3794 <x>: issued 4, standing 2, superseded 1, withdrawn 1,
share 50.00%, kinds 2, latest standing quarterly 2027-01-01 to
2027-03-31 version 1 on 2027-04-10.
Omar3794: issued 1, standing 1, superseded 0, withdrawn 0,
share 100.00%, kinds 1, latest standing monthly 2027-01-01 to
2027-01-31 version 2 on 2027-04-12.
Sara3794: issued 0 by then, share undefined, none by then.
Early as-of 2027-04-09: issued 0, after 6, share undefined.
Withdrawing Mar (id 3) on the issued-report screen moves the
board: standing 2, share 40.00%, =Mona3794 share 25.00%.
CSV: header + 3 rows, as-of in every row, '=Mona3794 escaped.
No as-of: share undefined, CSV refused naming asof; bad date
named, no counts.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ASOF = "2027-04-15"


class IssuerBoard3794Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 4, 10)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3794 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "=Mona3794 <x>",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        self.post_ok(
            "/reports/issue",
            {"start": "2027-02-01", "end": "2027-02-28", "reason": ""},
        )
        self.post_ok(
            "/reports/issue",
            {"start": "2027-03-01", "end": "2027-03-31", "reason": ""},
        )
        self.post_ok(
            "/reports/quarter/issue",
            {"year": "2027", "quarter": "1", "reason": ""},
        )
        self.handover("Omar3794", "2027-04-11")
        self.today = date(2027, 4, 12)
        self.post_ok(
            "/reports/issue",
            {
                "start": "2027-01-01",
                "end": "2027-01-31",
                "reason": "Corrected3794",
            },
        )
        self.post_ok("/reports/issued/2/withdraw", {"reason": "Wrong3794"})
        self.handover("Sara3794", "2027-04-19")
        self.today = date(2027, 4, 20)
        self.post_ok(
            "/reports/issue",
            {"start": "2027-04-01", "end": "2027-04-30", "reason": ""},
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def handover(self, name: str, effective: str) -> None:
        self.post_ok(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": name,
                "effective_date": effective,
                "reason": "rotation3794",
                "reassign_open_actions": "no",
            },
        )

    def test_issuer_board(self) -> None:
        body = self.get_ok(f"/issuer-board?asof={ASOF}")
        for needle in (
            "Issuer board",
            "issuers: 3",
            "issued: 5",
            "standing: 3",
            "superseded: 1",
            "withdrawn: 1",
            "standing share: 60.00%",
            "issued after as-of: 1",
            "=Mona3794 &lt;x&gt;",
            "4 issued · 2 standing · 1 superseded · 1 withdrawn · 2 kinds",
            "50.00%",
            "quarterly 2027-01-01 to 2027-03-31 version 1 on 2027-04-10",
            "Omar3794",
            "1 issued · 1 standing · 0 superseded · 0 withdrawn · 1 kinds",
            "100.00%",
            "monthly 2027-01-01 to 2027-01-31 version 2 on 2027-04-12",
            "Sara3794",
            "none by then",
            "undefined",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("=Mona3794 <x>", body)
        self.assertEqual(body.count("Issuer board</a>"), 1)

        early = self.get_ok("/issuer-board?asof=2027-04-09")
        self.assertIn("issued: 0", early)
        self.assertIn("issued after as-of: 6", early)
        self.assertIn("standing share: undefined", early)

        status, _h, text = self.c.request("GET", f"/issuer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_issuer = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Mona3794 <x>", by_issuer)
        mona = by_issuer["'=Mona3794 <x>"]
        self.assertEqual(mona[2:8], ["4", "2", "1", "1", "50.00%", "2"])
        self.assertEqual(by_issuer["Sara3794"][6], "undefined")

        no_asof = self.get_ok("/issuer-board")
        self.assertIn("standing share: undefined", no_asof)
        refused = self.get_ok("/issuer-board.csv")
        self.assertIn("asof is empty", refused)
        bad = self.get_ok("/issuer-board?asof=not-a-date")
        self.assertIn("not-a-date", bad)
        self.assertNotIn("issued: 5", bad)

        self.post_ok("/reports/issued/3/withdraw", {"reason": "Late3794"})
        moved = self.get_ok(f"/issuer-board?asof={ASOF}")
        self.assertIn("standing: 2", moved)
        self.assertIn("standing share: 40.00%", moved)
        self.assertIn("25.00%", moved)


if __name__ == "__main__":
    unittest.main()
