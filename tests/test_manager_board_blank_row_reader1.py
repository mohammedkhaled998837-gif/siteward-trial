"""Manager board between clearing a first entry and the next manager.

Expected by hand: record Mona Adel from 2026-01-01, then clear
both fields. No manager is recorded then, so the manager board
at 2026-12-30 reads tenures 0, in post none, coverage
undefined, and its CSV is the header only; the board with no
as-of date also reads tenures 0. Then record Sara Nour from
2026-06-01: the board at 2026-12-30 reads tenures 1, in post
Sara Nour, days in post 212 (2026-06-01 to 2026-12-01 is
30+31+31+30+31+30 = 183 days, plus 29 to 2026-12-30).
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BASE = {
    "rule_set": "US-OSHA-1904",
    "company_name": "First Co",
    "import_date_format": "DMY",
    "hours_grain": "worker",
}


class ManagerBoardBlankRowReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))

    def tearDown(self):
        os.unlink(self.db)

    def post_manager(self, name, since):
        return self.c.post(
            "/settings",
            dict(BASE, safety_manager_name=name, safety_manager_since=since),
        )

    def test_board_reads_no_manager_after_clearing_first_entry(self):
        status, _h, _b = self.post_manager("Mona Adel", "2026-01-01")
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.post_manager("", "")
        self.assertTrue(status.startswith("303"), status)
        _status, _h, body = self.c.request("GET", "/manager-board?asof=2026-12-30")
        self.assertIn("tenures: 0", body)
        self.assertIn("in post: none", body)
        self.assertIn("coverage: undefined", body)
        _status, _h, body = self.c.request("GET", "/manager-board")
        self.assertIn("tenures: 0", body)
        _status, _h, body = self.c.request("GET", "/manager-board.csv?asof=2026-12-30")
        self.assertEqual(
            body,
            "asof,manager,state,effective_from,effective_to,days,reason\n",
        )
        status, _h, _b = self.post_manager("Sara Nour", "2026-06-01")
        self.assertTrue(status.startswith("303"), status)
        _status, _h, body = self.c.request("GET", "/manager-board?asof=2026-12-30")
        self.assertIn("tenures: 1", body)
        self.assertIn("in post: Sara Nour", body)
        self.assertIn("days in post: 212", body)


if __name__ == "__main__":
    unittest.main()
