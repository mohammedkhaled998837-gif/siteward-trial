"""Visitor induction acknowledgement register.

Hand calculation first (today 2027-01-11):
- VI-3178-A Amal3178 induction 2027-01-05, validity 30 ->
  valid through 2027-02-04, acknowledged 2027-01-05 signed.
- VI-3178-B Omar3178 induction 2027-01-10, validity 7,
  not_acknowledged -> pending by name.
- VI-3178-C Sara3178 induction 2026-12-01, validity 30 ->
  valid through 2026-12-31, expired 11 days on 2027-01-11.
- Live 3, acknowledged 2, pending 1, expired 1, 66.67%.
- Correct Omar to acknowledged 2027-01-11 -> 3/0, 100.00%.
- Withdraw Sara -> live 2, expired 0; restore -> live 3, expired 1.
- Export header + 3 rows, formula cell escaped.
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


class VisitorInduction3178Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Induction Site3178",
                "street_address": "1 Induction Way",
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

    def record(self, **over: str) -> dict[str, str]:
        fields = {
            "induction_id": "VI-3178-A",
            "site_id": "1",
            "visitor_name": "Amal3178",
            "organisation": "=SUM(A1)",
            "host_name": "Host3178",
            "inductor": "Inductor3178",
            "induction_date": "2027-01-05",
            "topics": "assembly point, PPE, reporting hazards",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-05",
            "ack_method": "signed sheet",
            "validity_days": "30",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_induction_acknowledgement_expiry_and_export(self) -> None:
        body = self.get_ok("/visitor-inductions")
        self.assertIn("Live visitor inductions: 0", body)
        self.assertIn("undefined", body)

        # Refusals by name, nothing stored.
        for over, needle in [
            ({"topics": ""}, "topics"),
            ({"escort": ""}, "escort is not chosen"),
            ({"acknowledgement": ""}, "acknowledgement is not chosen"),
            ({"ack_method": ""}, "ack_method"),
            ({"ack_date": "2027-01-04"}, "before the induction date"),
            ({"validity_days": ""}, "validity_days"),
            ({"validity_days": "0"}, "validity_days"),
            (
                {"acknowledgement": "not_acknowledged"},
                "not_acknowledged record carries ack_date",
            ),
        ]:
            self.post_refused("/visitor-inductions", self.record(**over), needle)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_inductions"), [(0,)])

        self.post_ok("/visitor-inductions", self.record())
        self.post_ok(
            "/visitor-inductions",
            self.record(
                induction_id="VI-3178-B",
                visitor_name="Omar3178",
                organisation="Beta3178",
                induction_date="2027-01-10",
                escort="unescorted",
                acknowledgement="not_acknowledged",
                ack_date="",
                ack_method="",
                validity_days="7",
            ),
        )
        self.post_ok(
            "/visitor-inductions",
            self.record(
                induction_id="VI-3178-C",
                visitor_name="Sara3178",
                organisation="Gamma3178",
                induction_date="2026-12-01",
                ack_date="2026-12-01",
            ),
        )
        # Duplicate ID (case differs) and same live visitor at the
        # same site again are refused, rows unchanged.
        self.post_refused(
            "/visitor-inductions",
            self.record(induction_id="vi-3178-a", visitor_name="Other3178"),
            "already recorded",
        )
        self.post_refused(
            "/visitor-inductions",
            self.record(induction_id="VI-3178-D", visitor_name="amal3178"),
            "already has a live visitor induction",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_inductions"), [(3,)])

        body = self.get_ok("/visitor-inductions")
        self.assertIn("Live visitor inductions: 3", body)
        self.assertIn("acknowledged: 2", body)
        self.assertIn("pending acknowledgement: 1", body)
        self.assertIn("expired: 1", body)
        self.assertIn("66.67%", body)
        self.assertIn("Omar3178", body)
        self.assertIn("2027-02-04", body)
        self.assertIn("expired 11 days ago", body)

        # Late acknowledgement by correction with a reason.
        omar_pk = self.sql(
            "SELECT id FROM visitor_inductions WHERE induction_id='VI-3178-B'"
        )[0][0]
        detail = self.get_ok(f"/visitor-inductions/{omar_pk}")
        self.assertIn("Omar3178", detail)
        self.post_ok(
            f"/visitor-inductions/{omar_pk}",
            {
                "form": "correct",
                "visitor_name": "Omar3178",
                "organisation": "Beta3178",
                "host_name": "Host3178",
                "inductor": "Inductor3178",
                "induction_date": "2027-01-10",
                "topics": "assembly point, PPE, reporting hazards",
                "escort": "unescorted",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-11",
                "ack_method": "signed sheet",
                "validity_days": "7",
                "notes": "",
                "reason": "signed after the tour3178",
                "actor": "Manager3178",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/visitor-inductions")
        self.assertIn("acknowledged: 3", body)
        self.assertIn("pending acknowledgement: 0", body)
        self.assertIn("100.00%", body)
        self.assertIn("expired: 1", body)
        detail = self.get_ok(f"/visitor-inductions/{omar_pk}")
        self.assertIn("not_acknowledged -&gt; acknowledged", detail)

        # Withdraw the expired record, then restore it.
        sara_pk = self.sql(
            "SELECT id FROM visitor_inductions WHERE induction_id='VI-3178-C'"
        )[0][0]
        self.post_ok(
            f"/visitor-inductions/{sara_pk}",
            {
                "form": "withdraw",
                "reason": "left the project3178",
                "actor": "Manager3178",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/visitor-inductions")
        self.assertIn("Live visitor inductions: 2", body)
        self.assertIn("expired: 0", body)
        self.post_ok(
            f"/visitor-inductions/{sara_pk}",
            {
                "form": "restore",
                "reason": "returning3178",
                "actor": "Manager3178",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/visitor-inductions")
        self.assertIn("Live visitor inductions: 3", body)
        self.assertIn("expired: 1", body)

        status, _h, text = self.c.request("GET", "/visitor-inductions.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 4)
        self.assertIn("'=SUM(A1)", str(text))


if __name__ == "__main__":
    unittest.main()
