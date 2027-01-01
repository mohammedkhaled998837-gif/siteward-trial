"""Issuer board counts a respelled issuer once.

Hand calculation first, as of 2027-04-15: "Mona 145000" issues
monthly Jan v1 and Feb v1 on 2027-04-10; Omar145000, effective
2027-04-11, issues monthly Mar v1 and quarterly Q1 v1 on
2027-04-12, and Feb is withdrawn; Mona returns respelled
"MONA 145000" effective 2027-04-13 and re-issues Jan v2 with a
reason on 2027-04-14. Issuers 2 not 3, issued 5, standing 3,
superseded 1, withdrawn 1, standing share 60.00%. Mona: issued
3, standing 1, superseded 1, withdrawn 1, share 33.33%, kinds
1, latest standing monthly 2027-01-01 to 2027-01-31 version 2
on 2027-04-14. Omar: issued 2, standing 2, share 100.00%,
kinds 2, latest quarterly 2027-01-01 to 2027-03-31 version 1
on 2027-04-12. CSV header + 2 rows, issued sums to 5, "Mona
145000" once. Issuing monthly Apr on 2027-05-01 keeps issuers
2 as of 2027-05-02: issued 6, standing 4, share 66.67%; Mona
issued 4, standing 2, share 50.00%.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IssuerBoardRespelledWd145000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 4, 10)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board145000 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mona 145000",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.issue("2027-01-01", "2027-01-31")
        self.issue("2027-02-01", "2027-02-28")
        self.handover("Omar145000", "2027-04-11")
        self.today = date(2027, 4, 12)
        self.issue("2027-03-01", "2027-03-31")
        self.post_ok(
            "/reports/quarter/issue",
            {"year": "2027", "quarter": "1", "reason": ""},
        )
        self.post_ok("/reports/issued/2/withdraw", {"reason": "Wrong145000"})
        self.handover("MONA 145000", "2027-04-13")
        self.today = date(2027, 4, 14)
        self.issue("2027-01-01", "2027-01-31", "Corrected145000")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def issue(self, start: str, end: str, reason: str = "") -> None:
        self.post_ok("/reports/issue", {"start": start, "end": end, "reason": reason})

    def handover(self, name: str, effective: str) -> None:
        self.post_ok(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": name,
                "effective_date": effective,
                "reason": "rotation145000",
                "reassign_open_actions": "no",
            },
        )

    def test_respelled_issuer_counted_once(self) -> None:
        body = self.get_ok("/issuer-board?asof=2027-04-15")
        for needle in (
            "issuers: 2",
            "issued: 5",
            "standing: 3",
            "superseded: 1",
            "withdrawn: 1",
            "standing share: 60.00%",
            "issued after as-of: 0",
            "Mona 145000",
            "3 issued · 1 standing · 1 superseded · 1 withdrawn · 1 kinds",
            "33.33%",
            "monthly 2027-01-01 to 2027-01-31 version 2 on 2027-04-14",
            "Omar145000",
            "2 issued · 2 standing · 0 superseded · 0 withdrawn · 2 kinds",
            "100.00%",
            "quarterly 2027-01-01 to 2027-03-31 version 1 on 2027-04-12",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("MONA 145000", body)

        csv_body = self.get_ok("/issuer-board.csv?asof=2027-04-15")
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 5)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 145000"), 1)
        by_issuer = {r[1]: r for r in rows[1:]}
        self.assertEqual(
            by_issuer["Mona 145000"][2:8], ["3", "1", "1", "1", "33.33%", "1"]
        )
        self.assertEqual(
            by_issuer["Omar145000"][2:8], ["2", "2", "0", "0", "100.00%", "2"]
        )

        self.today = date(2027, 5, 1)
        self.issue("2027-04-01", "2027-04-30")
        moved = self.get_ok("/issuer-board?asof=2027-05-02")
        for needle in (
            "issuers: 2",
            "issued: 6",
            "standing: 4",
            "standing share: 66.67%",
            "4 issued · 2 standing · 1 superseded · 1 withdrawn · 1 kinds",
            "50.00%",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
