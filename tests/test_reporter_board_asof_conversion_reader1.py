"""Reporter board: a conversion counts from its own day, not before.

Hand calculation first (real workday, reader round 72): Sara
reports a hazard on 2027-01-20. The manager reads the reporter
board as of 2027-02-10, then converts the report to a corrective
action on 2027-02-12 (the action's created_date).
- As of 2027-02-10 the conversion has not happened yet:
  live 1, hazards 1, converted 0, open 1, converted share
  0.00%, oldest open HZ-R72 on 2027-01-20, 21 days old.
  Screen and CSV agree.
- As of 2027-02-12: live 1, converted 1, open 0, converted
  share 100.00%, no open report.
Reading the board again as of 2027-02-10 after the conversion
must still show the 2027-02-10 figures; today's conversion does
not rewrite that day.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client


class ReporterBoardAsofConversionReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok("/sites", {"name": "Site R72", **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reader Co R72",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        headers = self.post_ok(
            "/hazards",
            {
                "report_id": "HZ-R72",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-20",
                "reporter": "Sara R72",
                "location": "Bay R72",
                "description": "Guard missing R72",
                "immediate_action": "Stopped R72",
            },
        )
        self.report_pk = int(headers["Location"].rstrip("/").rsplit("/", 1)[-1])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def board(self, asof: str) -> str:
        status, _h, body = self.c.request("GET", f"/reporter-board?asof={asof}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_conversion_counts_from_its_own_day(self) -> None:
        self.today = date(2027, 2, 12)
        self.post_ok(
            f"/hazards/{self.report_pk}/convert",
            {"title": "Fit guard R72", "owner": "Nadia R72", "due_date": "2027-02-20"},
        )
        before = self.board("2027-02-10")
        for needle in (
            "live reports: 1",
            "hazards: 1",
            "converted: 0",
            "open: 1",
            "converted share: 0.00%",
            "HZ-R72",
            "21 days old",
        ):
            self.assertIn(needle, before)
        status, _h, text = self.c.request("GET", "/reporter-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[1],
            [
                "2027-02-10",
                "Sara R72",
                "1",
                "0",
                "1",
                "0",
                "1",
                "0",
                "0",
                "0.00%",
                "1",
                "HZ-R72",
                "2027-01-20",
            ],
        )
        on_day = self.board("2027-02-12")
        for needle in (
            "live reports: 1",
            "converted: 1",
            "open: 0",
            "converted share: 100.00%",
            "no open report",
        ):
            self.assertIn(needle, on_day)


if __name__ == "__main__":
    unittest.main()
