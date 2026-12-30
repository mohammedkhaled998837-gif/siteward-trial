"""Visitor/contractor site entry log: induction gate, host,
expected departure, overdue on site.

Hand calculation first (today 2027-01-11):
- V-2964 visitor Amal2964 in 08:00, expected out 12:00.
- C-2964 contractor Omar2964 in 08:30, expected out 16:00.
- C2-2964 contractor Sara2964 in 09:00, expected 10:00, out 09:45.
- Check as of 13:00: on site 2, overdue 1 (Amal, 60 minutes),
  departed 1.
- Correct Amal expected 12:00 -> 14:00: check 13:00 overdue 0.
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


class Visitors2964Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Gate Site2964",
                "street_address": "1 Gate Way",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "V-2964",
            "site_id": "1",
            "person_name": "Amal2964",
            "kind": "visitor",
            "company": "Acme2964",
            "host": "Nadia2964",
            "purpose": "Delivery2964",
            "entry_at": "2027-01-11 08:00",
            "expected_departure": "2027-01-11 12:00",
            "induction_confirmed": "yes",
            "induction_by": "Dina2964",
            "notes": "",
        }
        fields.update(over)
        return fields

    def check(self, as_of: str) -> str:
        return self.post_ok("/visitors", {"form": "check", "as_of": as_of})

    def test_entry_gate_overdue_and_sign_out(self) -> None:
        self.post_ok("/visitors", self.entry())
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="C-2964",
                person_name="Omar2964",
                kind="contractor",
                company="=SUM(A1)",
                entry_at="2027-01-11 08:30",
                expected_departure="2027-01-11 16:00",
            ),
        )
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="C2-2964",
                person_name="Sara2964",
                kind="contractor",
                entry_at="2027-01-11 09:00",
                expected_departure="2027-01-11 10:00",
            ),
        )
        sara_pk = self.sql("SELECT id FROM visitor_entries WHERE entry_id='C2-2964'")[
            0
        ][0]
        self.post_ok(
            f"/visitors/{sara_pk}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 09:45",
                "actor": "Gate2964",
            },
        )
        body = self.check("2027-01-11 13:00")
        self.assertIn("on site: 2", body)
        self.assertIn("overdue on site: 1", body)
        self.assertIn("departed: 1", body)
        self.assertIn("Amal2964", body)
        self.assertIn("60 minutes overdue", body)

        # Refusals save nothing.
        self.post_refused(
            "/visitors",
            self.entry(entry_id="C9-2964", person_name="omar2964", kind="contractor"),
            "already on site",
        )
        self.post_refused(
            "/visitors",
            self.entry(entry_id="v-2964", person_name="Other2964"),
            "already recorded",
        )
        self.post_refused(
            "/visitors",
            self.entry(
                entry_id="V9-2964",
                person_name="NoInduction2964",
                induction_confirmed="no",
            ),
            "induction",
        )
        self.post_refused(
            "/visitors",
            self.entry(
                entry_id="V8-2964",
                person_name="Early2964",
                expected_departure="2027-01-11 07:00",
            ),
            "expected_departure",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_entries"), [(3,)])

        amal_pk = self.sql("SELECT id FROM visitor_entries WHERE entry_id='V-2964'")[0][
            0
        ]
        self.post_ok(
            f"/visitors/{amal_pk}",
            {
                "form": "correct",
                "host": "Nadia2964",
                "expected_departure": "2027-01-11 14:00",
                "reason": "Meeting ran long2964",
                "actor": "Dina2964",
                "event_date": "2027-01-11",
            },
        )
        body = self.check("2027-01-11 13:00")
        self.assertIn("overdue on site: 0", body)
        detail = self.get_ok(f"/visitors/{amal_pk}")
        self.assertIn("2027-01-11 12:00 -&gt; 2027-01-11 14:00", detail)

        self.post_ok(
            f"/visitors/{amal_pk}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 13:30",
                "actor": "Gate2964",
            },
        )
        self.assertIn("on site: 1", self.check("2027-01-11 13:35"))
        self.post_ok(
            f"/visitors/{amal_pk}",
            {
                "form": "reopen",
                "reason": "Signed out in error2964",
                "actor": "Gate2964",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("on site: 2", self.check("2027-01-11 13:40"))
        self.post_ok(
            f"/visitors/{amal_pk}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 13:45",
                "actor": "Gate2964",
            },
        )

        omar_pk = self.sql("SELECT id FROM visitor_entries WHERE entry_id='C-2964'")[0][
            0
        ]
        self.post_ok(
            f"/visitors/{omar_pk}",
            {
                "form": "withdraw",
                "reason": "Duplicate badge2964",
                "actor": "Dina2964",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("on site: 0", self.check("2027-01-11 14:00"))
        self.post_ok(
            f"/visitors/{omar_pk}",
            {
                "form": "restore",
                "reason": "Badge was his2964",
                "actor": "Dina2964",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("on site: 1", self.check("2027-01-11 14:00"))

        status, _h, body = self.c.request("GET", "/visitors.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)  # header + 3 entries
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=SUM(A1)", flat)
        self.assertIn("departed", flat)
        self.assertIn("on site", flat)


if __name__ == "__main__":
    unittest.main()
