"""One visitor is not on site at two sites at once (watchdog1007p16).

Hand calculation first (today 2027-01-11; Alpha1007P16 and
Beta1007P16 opened 2026-12-01):
- V-A1007P16 Nadia1007P16 at Alpha in 2027-01-11 08:00, expected
  12:00: on site 1, departed 0, entries 1.
- V-B1007P16 "nadia1007p16" at Beta in 09:00, expected 13:00,
  overlaps the open Alpha visit: refused naming V-A1007P16 and
  Alpha1007P16; on site stays 1, entries stay 1.
- V-C1007P16 Omar1007P16 at Beta in 09:00, expected 13:00: a
  different person, stands; on site 2, entries 2.
- Nadia signs out of Alpha at 10:00: on site 1, departed 1.
  V-D1007P16 Nadia1007P16 at Beta in 10:00, expected 12:00, touches
  the Alpha departure: stands; on site 2, departed 1, entries 3.
- Reopening Nadia's Alpha sign-out would make Alpha 08:00-open,
  overlapping Beta 10:00-open: refused naming V-D1007P16; Alpha
  departed_at stays 2027-01-11 10:00, on site 2, departed 1.
- V-E1007P16 Omar1007P16 at Alpha in 07:00, expected 07:30, entered
  late and still open, overlaps his Beta visit 09:00-open: refused
  naming V-C1007P16; entries stay 3.
Final: entries 3, on site 2, departed 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorTwoSitesWatchdog1007P16Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1007P16", "Beta1007P16"):
            status, _h, body = self.c.post(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
            self.assertTrue(status.startswith("303"), (name, status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def entry(self, **over: str) -> tuple[str, str]:
        fields = {
            "entry_id": "V-A1007P16",
            "site_id": "1",
            "person_name": "Nadia1007P16",
            "kind": "contractor",
            "company": "Acme1007P16",
            "host": "Host1007P16",
            "purpose": "Gate1007P16",
            "entry_at": "2027-01-11 08:00",
            "expected_departure": "2027-01-11 12:00",
            "induction_confirmed": "yes",
            "induction_by": "Inductor1007P16",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/visitors", fields)
        return str(status), str(body)

    def counts(self) -> tuple[int, int, int]:
        row = self.sql(
            "SELECT COUNT(*), SUM(withdrawn=0 AND departed_at=''), "
            "SUM(withdrawn=0 AND departed_at<>'') FROM visitor_entries"
        )[0]
        return int(row[0]), int(row[1]), int(row[2])

    def pk(self, entry_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM visitor_entries WHERE entry_id='{entry_id}'")[0][
                0
            ]
        )

    def test_visitor_not_on_two_sites_at_once(self) -> None:
        status, body = self.entry()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 1, 0))

        status, body = self.entry(
            entry_id="V-B1007P16",
            site_id="2",
            person_name="nadia1007p16",
            entry_at="2027-01-11 09:00",
            expected_departure="2027-01-11 13:00",
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("V-A1007P16", body)
        self.assertIn("Alpha1007P16", body)
        self.assertEqual(self.counts(), (1, 1, 0))

        status, body = self.entry(
            entry_id="V-C1007P16",
            site_id="2",
            person_name="Omar1007P16",
            entry_at="2027-01-11 09:00",
            expected_departure="2027-01-11 13:00",
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (2, 2, 0))

        status, _h, body = self.c.post(
            f"/visitors/{self.pk('V-A1007P16')}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 10:00",
                "actor": "Gate1007P16",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (2, 1, 1))

        status, body = self.entry(
            entry_id="V-D1007P16",
            site_id="2",
            entry_at="2027-01-11 10:00",
            expected_departure="2027-01-11 12:00",
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (3, 2, 1))

        status, _h, body = self.c.post(
            f"/visitors/{self.pk('V-A1007P16')}",
            {
                "form": "reopen",
                "reason": "sign-out was wrong1007P16",
                "actor": "Gate1007P16",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("V-D1007P16", body)
        self.assertEqual(
            self.sql(
                "SELECT departed_at FROM visitor_entries WHERE entry_id='V-A1007P16'"
            )[0][0],
            "2027-01-11 10:00",
        )
        self.assertEqual(self.counts(), (3, 2, 1))

        status, body = self.entry(
            entry_id="V-E1007P16",
            person_name="Omar1007P16",
            entry_at="2027-01-11 07:00",
            expected_departure="2027-01-11 07:30",
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("V-C1007P16", body)
        self.assertEqual(self.counts(), (3, 2, 1))
