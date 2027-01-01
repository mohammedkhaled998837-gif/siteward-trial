"""A site cannot close while a visitor is still on site.

Hand calculation first (today 2027-01-11): site Alpha1016Q3 opened
2026-12-01. Visitor V1016Q3 Nadia1016Q3 signed in 2027-01-08
08:00, expected out 12:00, no sign-out: entries 1, on site 1,
departed 0. Closing the site on 2027-01-09 would close it over a
visitor still on site, and a sign-out dated after closure is
refused, so closure is refused naming the entry and the visitor;
the site stays open. After sign-out at 2027-01-08 11:00 (3 hours
on site: on site 0, departed 1), closing on 2027-01-09 stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteCloseVisitorOnSiteWatchdog1016Q3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1016Q3",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/visitors",
            {
                "entry_id": "V1016Q3",
                "site_id": "1",
                "person_name": "Nadia1016Q3",
                "kind": "contractor",
                "company": "Acme1016Q3",
                "host": "Host1016Q3",
                "purpose": "Delivery1016Q3",
                "entry_at": "2027-01-08 08:00",
                "expected_departure": "2027-01-08 12:00",
                "induction_confirmed": "yes",
                "induction_by": "Inductor1016Q3",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def counts(self) -> tuple[int, int, int]:
        row = self.sql(
            "SELECT COUNT(*), SUM(withdrawn=0 AND departed_at=''), "
            "SUM(withdrawn=0 AND departed_at<>'') FROM visitor_entries"
        )[0]
        return int(row[0]), int(row[1]), int(row[2])

    def test_site_cannot_close_while_visitor_on_site(self) -> None:
        self.assertEqual(self.counts(), (1, 1, 0))
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-09", "closure_reason": "done1016q3"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("V1016Q3", body)
        self.assertIn("Nadia1016Q3", body)
        self.assertIn("still on site", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])
        self.assertEqual(self.counts(), (1, 1, 0))

        # Control: once the sign-out is recorded, closing stands.
        pk = int(self.sql("SELECT id FROM visitor_entries")[0][0])
        status, _h, body = self.c.post(
            f"/visitors/{pk}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-08 11:00",
                "actor": "Gate1016Q3",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 0, 1))
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-09", "closure_reason": "done1016q3"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-01-09",)])


if __name__ == "__main__":
    unittest.main()
