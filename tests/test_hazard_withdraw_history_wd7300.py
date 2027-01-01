"""Hazard withdraw/restore history kept (wd7300).

Hand first, today 2027-01-11: HZ-7300 hazard reported
2027-01-08, live 1, open 1, withdrawn 0, age 3 days. Withdraw
"entered twice7300": live 0, withdrawn 1. Restore: live 1,
open 1, withdrawn 0, and detail page and CSV still name the
withdrawal reason and the restore. Withdraw again
"duplicate7300": history names all three events.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class HazardWithdrawHistoryWd7300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha Yard7300", **SITE})
        self.post_ok(
            "/hazards",
            {
                "report_id": "HZ-7300",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "Mona7300",
                "location": "Deck7300",
                "description": "Unguarded edge7300",
                "immediate_action": "",
            },
        )
        self.pk = int(self.sql("SELECT MAX(id) FROM hazard_reports")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_withdraw_restore_history_kept(self) -> None:
        page = self.get_ok("/hazards")
        self.assertIn("1 live report(s)", page)
        self.assertIn("1 open", page)
        self.assertIn("0 withdrawn report(s)", page)

        self.post_ok(f"/hazards/{self.pk}/withdraw", {"reason": "entered twice7300"})
        page = self.get_ok("/hazards")
        self.assertIn("0 live report(s)", page)
        self.assertIn("1 withdrawn report(s)", page)
        self.assertIn("entered twice7300", self.get_ok(f"/hazards/{self.pk}"))

        self.post_ok(f"/hazards/{self.pk}/restore", {})
        page = self.get_ok("/hazards")
        self.assertIn("1 live report(s)", page)
        self.assertIn("1 open", page)
        self.assertIn("0 withdrawn report(s)", page)
        detail = self.get_ok(f"/hazards/{self.pk}")
        self.assertIn("entered twice7300", detail)
        self.assertIn("estored", detail)
        csv_body = self.get_ok("/hazards.csv")
        self.assertIn("HZ-7300", csv_body)
        self.assertIn("entered twice7300", csv_body)
        self.assertIn("estored", csv_body)

        self.post_ok(f"/hazards/{self.pk}/withdraw", {"reason": "duplicate7300"})
        detail = self.get_ok(f"/hazards/{self.pk}")
        self.assertIn("entered twice7300", detail)
        self.assertIn("duplicate7300", detail)
        csv_body = self.get_ok("/hazards.csv")
        self.assertIn("entered twice7300", csv_body)
        self.assertIn("duplicate7300", csv_body)


if __name__ == "__main__":
    unittest.main()
