"""Manager board: safety-manager tenures at an entered date.

Hand calculation first (as-of 2027-02-10):
- =Mona3687 first manager from 2026-01-05, handover to
  Omar3687 effective 2026-07-05 (reason rotation3687):
  completed, 2026-01-05 to 2026-07-05 = 181 days.
- Omar3687 handover to Sara3687 effective 2027-01-05
  (reason leave3687): completed, 184 days, the longest
  completed tenure.
- Sara3687 in post at the as-of, 2027-01-05 to 2027-02-10
  = 36 days in post.
Board: tenures 3, started by then 3, handovers by then 2,
in post Sara3687, days in post 36, completed 2, longest
completed Omar3687 184 days, span 2026-01-05..2027-02-10
= 401 days, covered 181+184+36 = 401, coverage 100.00%,
gap days 0, overlap days 0, starting after 0.
Recording a handover to =Lina3687 effective 2027-02-15 on
the Settings screen moves the board at the same as-of:
Sara3687 still in post then, starting after 1, next
handover =Lina3687 2027-02-15; CSV header + 4 rows, as-of
in every row, formula name escaped, Sara in post, Lina not
yet started.
Before the first start (2025-12-31): in post none named,
coverage undefined. No as-of: recorded counts only, coverage
undefined, CSV refused naming asof. Bad as-of named, no
counts.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ManagerBoard3687Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3687 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "=Mona3687",
                "safety_manager_since": "2026-01-05",
            },
        )
        self.handover("Omar3687", "2026-07-05", "rotation3687")
        self.handover("Sara3687", "2027-01-05", "leave3687")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(3,)])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def handover(self, name: str, effective: str, reason: str) -> None:
        self.post_ok(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": name,
                "effective_date": effective,
                "reason": reason,
                "reassign_open_actions": "no",
            },
        )

    def test_board_hand_calc_csv_and_screen_move(self) -> None:
        body = self.get_ok("/manager-board?asof=2027-02-10")
        for needle in (
            "Manager board",
            "tenures: 3",
            "started by then: 3",
            "handovers by then: 2",
            "in post: Sara3687",
            "days in post: 36",
            "completed: 2",
            "longest completed: Omar3687 (184 days)",
            "coverage: 100.00%",
            "gap days: 0",
            "overlap days: 0",
            "starting after: 0",
            "=Mona3687",
            "181 days",
            "rotation3687",
            "leave3687",
            "/manager-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)

        # Recording the next handover on Settings moves the
        # board at the same as-of: Sara was still in post then.
        self.handover("=Lina3687", "2027-02-15", "return3687")
        body = self.get_ok("/manager-board?asof=2027-02-10")
        self.assertIn("in post: Sara3687", body)
        self.assertIn("starting after: 1", body)
        self.assertIn("next handover: =Lina3687 (2027-02-15)", body)

        status, _h, raw = self.c.request("GET", "/manager-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5, rows)
        self.assertTrue(all(r[0] == "2027-02-10" for r in rows[1:]), rows)
        by_name = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Mona3687", by_name)
        self.assertIn("'=Lina3687", by_name)
        self.assertEqual(by_name["'=Mona3687"][2], "completed", rows)
        self.assertEqual(by_name["Omar3687"][2], "completed", rows)
        self.assertEqual(by_name["Sara3687"][2], "in post", rows)
        self.assertEqual(by_name["'=Lina3687"][2], "not yet started", rows)

    def test_before_first_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/manager-board?asof=2025-12-31")
        self.assertIn("in post: none", body)
        self.assertIn("coverage: undefined", body)
        self.assertIn("started by then: 0", body)
        body = self.get_ok("/manager-board")
        self.assertIn("tenures: 3", body)
        self.assertIn("coverage: undefined", body)
        self.assertIn("no date is assumed", body)
        _s, _h, raw = self.c.request("GET", "/manager-board.csv")
        self.assertIn("asof is empty", raw)
        body = self.get_ok("/manager-board?asof=2027-02-29")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("in post:", body)


if __name__ == "__main__":
    unittest.main()
