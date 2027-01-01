"""Respelled visitor induction is the same visitor.

Hand calculation first (today 2027-01-11):
- VI-46000-A "Amal 46000", induction 2027-01-05, validity 30,
  acknowledged 2027-01-05 -> valid through 2027-02-04.
  Live 1, acknowledged 1, pending 0, expired 0, 100.00%.
- VI-46000-B "amal  46000" (lowercase, double space) at the
  same site is the same visitor: refused naming VI-46000-A,
  rows and live stay 1.
- Omar46000, induction 2027-01-10, validity 7, not
  acknowledged: live 2, acknowledged 1, pending 1, 50.00%.
- Correcting Omar46000 to "AMAL  46000" is refused naming
  VI-46000-A; Omar46000 stands.
- Withdraw Amal: live 1, acknowledged 0, pending 1, 0.00%.
  Re-recording "amal  46000" as VI-46000-C stands because the
  withdrawn record does not block: rows 3, live 2,
  acknowledged 1, pending 1, 50.00%.
- Restoring VI-46000-A is refused naming VI-46000-C; live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorInductionRespelledWd46000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Induction Site46000",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _headers, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def record(self, **over: str) -> dict[str, str]:
        fields = {
            "induction_id": "VI-46000-A",
            "site_id": "1",
            "visitor_name": "Amal 46000",
            "organisation": "Alpha46000",
            "host_name": "Host46000",
            "inductor": "Inductor46000",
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

    def pk(self, induction_id: str) -> int:
        return int(
            self.sql(
                "SELECT id FROM visitor_inductions WHERE induction_id=?",
                (induction_id,),
            )[0][0]
        )

    def assert_counts(
        self, live: int, acknowledged: int, pending: int, percent: str
    ) -> None:
        body = self.get_ok("/visitor-inductions")
        self.assertIn(f"Live visitor inductions: {live}", body)
        self.assertIn(f"acknowledged: {acknowledged}", body)
        self.assertIn(f"pending acknowledgement: {pending}", body)
        self.assertIn("expired: 0", body)
        self.assertIn(percent, body)

    def test_respelled_visitor_is_not_counted_twice(self) -> None:
        self.post_ok("/visitor-inductions", self.record())
        self.assert_counts(1, 1, 0, "100.00%")
        self.assertIn("2027-02-04", self.get_ok("/visitor-inductions"))

        self.post_refused(
            "/visitor-inductions",
            self.record(induction_id="VI-46000-B", visitor_name="amal  46000"),
            "VI-46000-A",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_inductions"), [(1,)])
        self.assert_counts(1, 1, 0, "100.00%")

        self.post_ok(
            "/visitor-inductions",
            self.record(
                induction_id="VI-46000-D",
                visitor_name="Omar46000",
                organisation="Beta46000",
                induction_date="2027-01-10",
                acknowledgement="not_acknowledged",
                ack_date="",
                ack_method="",
                validity_days="7",
            ),
        )
        self.assert_counts(2, 1, 1, "50.00%")

        omar_pk = self.pk("VI-46000-D")
        self.post_refused(
            f"/visitor-inductions/{omar_pk}",
            {
                "form": "correct",
                "visitor_name": "AMAL  46000",
                "organisation": "Beta46000",
                "host_name": "Host46000",
                "inductor": "Inductor46000",
                "induction_date": "2027-01-10",
                "topics": "assembly point, PPE, reporting hazards",
                "escort": "escorted",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
                "validity_days": "7",
                "notes": "",
                "reason": "name checked46000",
                "actor": "Manager46000",
                "event_date": "2027-01-11",
            },
            "VI-46000-A",
        )
        self.assertEqual(
            self.sql(
                "SELECT visitor_name FROM visitor_inductions WHERE id=?",
                (omar_pk,),
            ),
            [("Omar46000",)],
        )
        self.assert_counts(2, 1, 1, "50.00%")

        amal_pk = self.pk("VI-46000-A")
        self.post_ok(
            f"/visitor-inductions/{amal_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice46000",
                "actor": "Manager46000",
                "event_date": "2027-01-11",
            },
        )
        self.assert_counts(1, 0, 1, "0.00%")

        self.post_ok(
            "/visitor-inductions",
            self.record(induction_id="VI-46000-C", visitor_name="amal  46000"),
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_inductions"), [(3,)])
        self.assert_counts(2, 1, 1, "50.00%")

        self.post_refused(
            f"/visitor-inductions/{amal_pk}",
            {
                "form": "restore",
                "reason": "sheet confirmed46000",
                "actor": "Manager46000",
                "event_date": "2027-01-11",
            },
            "VI-46000-C",
        )
        self.assert_counts(2, 1, 1, "50.00%")


if __name__ == "__main__":
    unittest.main()
