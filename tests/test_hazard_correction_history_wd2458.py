"""Hazard reporter/location typo: correction history names both.

Hand first, today 2027-01-11: HZ-2458 hazard reported
2027-01-08, unconverted, open 3 days on Today. Reporter written
"Monaa2458" and location "Deck egde2458"; correcting both with a
written reason must name old and new with the reason on the report
page and the CSV, keep it open 3 days, and a correction without a
reason is refused with nothing changed.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class HazardCorrectionHistoryWd2458Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha Yard2458", **SITE})
        self.post_ok(
            "/hazards",
            {
                "report_id": "HZ-2458",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "Monaa2458",
                "location": "Deck egde2458",
                "description": "Unguarded edge2458",
                "immediate_action": "",
            },
        )
        self.pk = int(self.sql("SELECT MAX(id) FROM hazard_reports")[0][0])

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def edit(self, reporter: str, location: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/hazards/{self.pk}/edit",
            {
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": reporter,
                "location": location,
                "description": "Unguarded edge2458",
                "immediate_action": "",
                "reason": reason,
            },
        )
        return str(status), str(body)

    def test_correction_names_old_new_and_reason(self) -> None:
        today = self.get_ok("/")
        self.assertIn("HZ-2458", today)
        self.assertIn("open 3 days", today)

        # No reason: refused, nothing changes.
        _status, body = self.edit("Mona2458", "Deck edge2458", "")
        self.assertIn("reason", body.lower())
        page = self.get_ok(f"/hazards/{self.pk}")
        self.assertIn("Monaa2458", page)
        self.assertIn("Deck egde2458", page)

        status, _body = self.edit(
            "Mona2458", "Deck edge2458", "reporter and place spelled wrong2458"
        )
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok(f"/hazards/{self.pk}")
        self.assertIn("Reporter: Mona2458", page)
        self.assertIn("Location: Deck edge2458", page)
        self.assertIn("Monaa2458", page)
        self.assertIn("Deck egde2458", page)
        self.assertIn("reporter and place spelled wrong2458", page)

        csv_body = self.get_ok("/hazards.csv")
        self.assertIn("Mona2458", csv_body)
        self.assertIn("Deck edge2458", csv_body)
        self.assertIn("Monaa2458", csv_body)
        self.assertIn("Deck egde2458", csv_body)
        self.assertIn("reporter and place spelled wrong2458", csv_body)

        today = self.get_ok("/")
        self.assertIn("HZ-2458", today)
        self.assertIn("open 3 days", today)


if __name__ == "__main__":
    unittest.main()
