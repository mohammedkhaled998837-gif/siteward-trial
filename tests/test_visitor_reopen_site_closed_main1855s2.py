"""Reopening a visitor sign-out after its site closed is refused.

Hand numbers first (today 2027-01-11): Alpha1855S2 opened
2026-12-01, Nadia1855S2 in 2027-01-07 08:00 out 11:00, so
entries 1, on site 0, departed 1. Closing Alpha on 2027-01-08
stands. Reopening the sign-out dated 2027-01-11 must refuse
naming Alpha1855S2 and 2027-01-08; she stays departed.
Control Beta1855S2 closed 2027-01-11 (closure day): reopening
dated 2027-01-11 stands (on site 1) and signing out again
2027-01-11 12:00 stands (departed 1). Gamma1855S2 stays open:
reopening stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorReopenSiteClosedMain1855S2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1855S2", "Beta1855S2", "Gamma1855S2"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def counts(self, site_id: int) -> tuple[int, int, int]:
        row = self.sql(
            "SELECT COUNT(*), SUM(withdrawn=0 AND departed_at=''), "
            f"SUM(withdrawn=0 AND departed_at<>'') FROM visitor_entries "
            f"WHERE site_id={site_id}"
        )[0]
        return int(row[0]), int(row[1]), int(row[2])

    def departed_visitor(self, site_id: int, entry_id: str, person: str) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": str(site_id),
                "person_name": person,
                "kind": "visitor",
                "company": "Acme1855S2",
                "host": "Host1855S2",
                "purpose": "Delivery1855S2",
                "entry_at": "2027-01-07 08:00",
                "expected_departure": "2027-01-07 12:00",
                "induction_confirmed": "yes",
                "induction_by": "Gate1855S2",
                "notes": "",
            },
        )
        pk = int(
            self.sql(f"SELECT id FROM visitor_entries WHERE site_id={site_id}")[0][0]
        )
        self.post_ok(
            f"/visitors/{pk}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-07 11:00",
                "actor": "Gate1855S2",
            },
        )
        self.assertEqual(self.counts(site_id), (1, 0, 1))
        return pk

    def reopen(self, pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/visitors/{pk}",
            {
                "form": "reopen",
                "reason": "sign-out was wrong1855S2",
                "actor": "Gate1855S2",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_reopen_after_site_closed_refused(self) -> None:
        pk = self.departed_visitor(1, "V-A1855S2", "Nadia1855S2")
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "done1855S2"},
        )
        status, body = self.reopen(pk)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1855S2", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(1), (1, 0, 1))

        # Control: closure day itself still reopens and signs out.
        pk = self.departed_visitor(2, "V-B1855S2", "Omar1855S2")
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-11", "closure_reason": "done1855S2"},
        )
        status, body = self.reopen(pk)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(2), (1, 1, 0))
        self.post_ok(
            f"/visitors/{pk}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 12:00",
                "actor": "Gate1855S2",
            },
        )
        self.assertEqual(self.counts(2), (1, 0, 1))

        # Control: an open site reopens as before.
        pk = self.departed_visitor(3, "V-G1855S2", "Lina1855S2")
        status, body = self.reopen(pk)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(3), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
