"""Corrective-action closure dated outside its site's life refused.

Hand numbers first: Alpha1540S19 opened 2026-12-01, action due
2027-01-07 closed 2027-01-09 (closed 1). Closing the site
2027-01-08 is refused naming the action closure 2027-01-09 and the
site stays open; withdraw the action and the site closure stands,
but restoring the closed action is refused naming Alpha1540S19 and
2027-01-08. Reopen the site, restore stands closed, and closing
the site on the closure day 2027-01-09 stands.
Beta1540S19: open action due 2027-01-09 withdrawn, site closed
2027-01-08, restore refused naming Beta1540S19 and 2027-01-08;
reopen and restore stands open.
Gamma1540S19: open action due 2027-01-07 withdrawn, site closed
2027-01-08, restore stands open (due inside the site's life), but
closing it on 2027-01-11 is refused naming Gamma1540S19 and
2027-01-08 and it stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionClosureSiteLifeWatchdog1540s19Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = [date(2027, 1, 9)]
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today[0]))
        for name in ("Alpha1540S19", "Beta1540S19", "Gamma1540S19"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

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

    def action(self, site_id: int, title: str, due: str) -> int:
        self.post_ok(
            "/actions/new",
            {
                "title": title,
                "description": "",
                "site_id": str(site_id),
                "owner": "Owner1540S19",
                "due_date": due,
            },
        )
        return int(self.sql("SELECT MAX(id) FROM actions")[0][0])

    def close_site(self, site_id: int, day: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/sites/{site_id}/close",
            {"closed_date": day, "closure_reason": "finished1540s19"},
        )
        return status, str(body)

    def test_action_closure_site_life(self) -> None:
        alpha = self.action(1, "Guard1540S19", "2027-01-07")
        self.post_ok(
            f"/actions/{alpha}",
            {
                "form": "close",
                "evidence_note": "guard fitted1540s19",
                "verified_by": "Verifier1540S19",
            },
        )
        self.assertEqual(
            self.sql(f"SELECT status, closed_date FROM actions WHERE id={alpha}"),
            [("closed", "2027-01-09")],
        )
        self.today[0] = date(2027, 1, 11)

        status, body = self.close_site(1, "2027-01-08")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("corrective action closure", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])

        self.post_ok(f"/actions/{alpha}/withdraw", {"reason": "wrong sheet1540s19"})
        status, body = self.close_site(1, "2027-01-08")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(f"/actions/{alpha}/restore", {})
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1540S19", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={alpha}"),
            [("withdrawn",)],
        )
        self.post_ok("/sites/1/reopen", {"reason": "closure wrong1540s19"})
        self.post_ok(f"/actions/{alpha}/restore", {})
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={alpha}"),
            [("closed",)],
        )
        status, body = self.close_site(1, "2027-01-09")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        beta = self.action(2, "Rail1540S19", "2027-01-09")
        self.post_ok(f"/actions/{beta}/withdraw", {"reason": "wrong1540s19"})
        status, body = self.close_site(2, "2027-01-08")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(f"/actions/{beta}/restore", {})
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Beta1540S19", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={beta}"),
            [("withdrawn",)],
        )
        self.post_ok("/sites/2/reopen", {"reason": "closure wrong1540s19"})
        self.post_ok(f"/actions/{beta}/restore", {})
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={beta}"), [("open",)]
        )

        gamma = self.action(3, "Sign1540S19", "2027-01-07")
        self.post_ok(f"/actions/{gamma}/withdraw", {"reason": "wrong1540s19"})
        status, body = self.close_site(3, "2027-01-08")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.post_ok(f"/actions/{gamma}/restore", {})
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={gamma}"), [("open",)]
        )
        status, _h, body = self.c.post(
            f"/actions/{gamma}",
            {
                "form": "close",
                "evidence_note": "sign fitted1540s19",
                "verified_by": "Verifier1540S19",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Gamma1540S19", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(f"SELECT status, closed_date FROM actions WHERE id={gamma}"),
            [("open", "")],
        )


if __name__ == "__main__":
    unittest.main()
