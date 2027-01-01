"""Mistyped first-aid kit placed date corrected from screen.

Hand expectation, written before running. Today 2027-01-11.
Kit FA-1855S6 placed typed 2027-01-09, really 2027-01-04,
interval 7 days, never checked: next due typed 2027-01-16,
corrected 2027-01-11. A complete check 2027-01-08 is refused
while the typed date stands and stands after correction.
Blank, future, identical, and after-a-standing-check
corrections are refused, nothing saved.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidPlacedDateTypoMain1855S6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1855S6",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-1855S6",
                "site_id": "1",
                "location": "Gate cabin1855S6",
                "contents": "bandages1855S6",
                "responsible": "Omar1855S6",
                "placed_date": "2027-01-09",
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, body = self.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(str(status).startswith("200"), (path, status))
        return str(body)

    def correct(self, placed_date: str) -> dict[str, str]:
        return {
            "form": "correct",
            "location": "Gate cabin1855S6",
            "contents": "bandages1855S6",
            "responsible": "Omar1855S6",
            "placed_date": placed_date,
            "check_interval_days": "7",
            "reason": "kit placed five days earlier1855S6",
            "actor": "Manager1855S6",
            "event_date": "2027-01-11",
        }

    def check(self) -> tuple[str, str]:
        return self.post(
            "/first-aid/1",
            {
                "form": "check",
                "checked_date": "2027-01-08",
                "checked_by": "Ana1855S6",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )

    def test_placed_date_typo_corrected(self) -> None:
        detail = self.get("/first-aid/1")
        self.assertIn("Placed: 2027-01-09", detail)
        self.assertIn("next check due 2027-01-16", detail)
        self.assertIn("name='placed_date'", detail)
        _status, body = self.check()
        self.assertIn("before the kit was placed (2027-01-09)", body)

        for bad in ("", "2027-01-12", "2027-01-09"):
            self.post_ok("/first-aid/1", self.correct(bad))
            self.assertIn("Placed: 2027-01-09", self.get("/first-aid/1"))

        self.post_ok("/first-aid/1", self.correct("2027-01-04"))
        detail = self.get("/first-aid/1")
        self.assertIn("Placed: 2027-01-04", detail)
        self.assertIn("next check due 2027-01-11", detail)
        self.assertIn("placed_date 2027-01-09 -&gt; 2027-01-04", detail)

        status, _body = self.check()
        self.assertTrue(status.startswith("303"), status)
        self.assertIn("2027-01-08 by Ana1855S6", self.get("/first-aid/1"))

        _status, body = self.post("/first-aid/1", self.correct("2027-01-10"))
        self.assertIn("2027-01-08", body)
        self.assertIn("Placed: 2027-01-04", self.get("/first-aid/1"))


if __name__ == "__main__":
    unittest.main()
