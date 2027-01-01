"""Correcting a fall area's opened date past its check.

Hand expectation (today 2027-03-10): area opened 2027-03-01,
ready check 2027-03-08. Correcting opened_date to 2027-03-09
puts the check before the area opened, so it is refused naming
both dates and opened_date stays 2027-03-01. Correcting it to
2027-03-08, the check day itself, records.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallOpenedAfterCheckReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-02-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FB-1",
                "site_id": "1",
                "location": "Roof edge",
                "protection_system": "guardrail system",
                "competent_person": "Dana",
                "check_interval_days": "7",
                "opened_date": "2027-03-01",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM fall_areas")[0][0])
        self.post_ok(
            f"/fall-board/{self.pk}/check",
            {
                "check_id": "FC-1",
                "checked_date": "2027-03-08",
                "checked_by": "Dana",
                "result": "ready",
                "findings": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def correct(self, opened: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/fall-board/{self.pk}",
            {
                "form": "correct",
                "location": "Roof edge",
                "protection_system": "guardrail system",
                "competent_person": "Dana",
                "check_interval_days": "7",
                "opened_date": opened,
                "notes": "",
                "reason": "date typo",
                "actor": "Dana",
                "event_date": "2027-03-10",
            },
        )
        return str(status), str(body)

    def test_opened_after_check_refused(self) -> None:
        status, body = self.correct("2027-03-09")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-03-09", body)
        self.assertIn("2027-03-08", body)
        self.assertEqual(
            self.sql("SELECT opened_date FROM fall_areas"), [("2027-03-01",)]
        )
        status, _body = self.correct("2027-03-08")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT opened_date FROM fall_areas"), [("2027-03-08",)]
        )


if __name__ == "__main__":
    unittest.main()
