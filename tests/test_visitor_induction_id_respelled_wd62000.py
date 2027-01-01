"""Respelled visitor induction ID is the same record.

Hand calculation first (today 2027-01-11):
- "VI 62000" Amal62000, induction 2027-01-05, validity 30,
  acknowledged 2027-01-05 -> valid through 2027-02-04.
  Live 1, acknowledged 1, pending 0, expired 0, 100.00%.
- A different visitor Omar62000 recorded as "vi  62000"
  (lowercase, double space) is the same induction ID
  respelled: refused naming the standing "VI 62000", rows
  and live stay 1. Content differs on purpose so only the
  ID guard can refuse.
- Omar62000 as "VI 62001", induction 2027-01-10, validity 7,
  not acknowledged: live 2, acknowledged 1, pending 1,
  50.00%.
- Withdraw "VI 62000": live 1, acknowledged 0, pending 1,
  0.00%. Re-recording Amal62000 as "vi  62000" still refused
  naming "VI 62000"; rows stay 2.
- Restore "VI 62000": live 2, acknowledged 1, pending 1,
  50.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorInductionIdRespelledWd62000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Induction Site62000",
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
            "induction_id": "VI 62000",
            "site_id": "1",
            "visitor_name": "Amal62000",
            "organisation": "Alpha62000",
            "host_name": "Host62000",
            "inductor": "Inductor62000",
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

    def omar(self, induction_id: str) -> dict[str, str]:
        return self.record(
            induction_id=induction_id,
            visitor_name="Omar62000",
            organisation="Beta62000",
            induction_date="2027-01-10",
            acknowledgement="not_acknowledged",
            ack_date="",
            ack_method="",
            validity_days="7",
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

    def test_respelled_induction_id_is_not_recorded_twice(self) -> None:
        self.post_ok("/visitor-inductions", self.record())
        self.assert_counts(1, 1, 0, "100.00%")
        self.assertIn("2027-02-04", self.get_ok("/visitor-inductions"))

        self.post_refused("/visitor-inductions", self.omar("vi  62000"), "VI 62000")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_inductions"), [(1,)])
        self.assert_counts(1, 1, 0, "100.00%")

        self.post_ok("/visitor-inductions", self.omar("VI 62001"))
        self.assert_counts(2, 1, 1, "50.00%")

        amal_pk = int(
            self.sql(
                "SELECT id FROM visitor_inductions WHERE induction_id=?",
                ("VI 62000",),
            )[0][0]
        )
        self.post_ok(
            f"/visitor-inductions/{amal_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice62000",
                "actor": "Manager62000",
                "event_date": "2027-01-11",
            },
        )
        self.assert_counts(1, 0, 1, "0.00%")

        self.post_refused(
            "/visitor-inductions",
            self.record(induction_id="vi  62000"),
            "VI 62000",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_inductions"), [(2,)])
        self.assert_counts(1, 0, 1, "0.00%")

        self.post_ok(
            f"/visitor-inductions/{amal_pk}",
            {
                "form": "restore",
                "reason": "sheet confirmed62000",
                "actor": "Manager62000",
                "event_date": "2027-01-11",
            },
        )
        self.assert_counts(2, 1, 1, "50.00%")


if __name__ == "__main__":
    unittest.main()
