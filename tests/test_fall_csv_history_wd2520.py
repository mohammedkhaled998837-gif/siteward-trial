"""Fall board CSV keeps area correction history.

Hand calculation first (today 2027-01-11, entered interval 7):
- FA-2520 opened 2027-01-01, readiness check ready
  2027-01-04 -> next due 2027-01-11, check due today,
  overdue 0, live areas 1.
- Location written "Roof egde2520 north", corrected to
  "Roof edge2520 north" with a reason; then competent
  person written "Danna2520", corrected to "Dana2520"
  with a second reason. Status and due date stand.
- CSV recipient must see both old -> new corrections and
  reasons, not the corrected values as if first recorded.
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


class FallCsvHistoryWd2520Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def pk(self) -> int:
        conn = sqlite3.connect(self.db)
        rows: list[tuple[Any, ...]] = conn.execute(
            "SELECT id FROM fall_areas WHERE area_id='FA-2520'"
        ).fetchall()
        conn.close()
        return int(rows[0][0])

    def correct(self, **overrides: str) -> str:
        fields = {
            "form": "correct",
            "location": "Roof edge2520 north",
            "protection_system": "guardrail system",
            "competent_person": "Danna2520",
            "check_interval_days": "7",
            "opened_date": "2027-01-01",
            "notes": "",
            "reason": "edge spelling2520",
            "actor": "Mona2520",
            "event_date": "2027-01-11",
        }
        fields.update(overrides)
        status, _h, body = self.c.post(f"/fall-board/{self.pk()}", fields)
        return f"{status}\n{body}"

    def test_csv_names_both_area_corrections(self) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FA-2520",
                "site_id": "1",
                "location": "Roof egde2520 north",
                "protection_system": "guardrail system",
                "competent_person": "Danna2520",
                "check_interval_days": "7",
                "opened_date": "2027-01-01",
                "notes": "",
            },
        )
        self.post_ok(
            f"/fall-board/{self.pk()}/check",
            {
                "check_id": "FC-2520",
                "checked_date": "2027-01-04",
                "checked_by": "Danna2520",
                "result": "ready",
                "findings": "",
            },
        )
        board = self.get_ok("/fall-board")
        self.assertIn("Live fall-protection areas: 1", board)
        self.assertIn("check due today: 1", board)
        self.assertIn("overdue: 0", board)

        self.assertTrue(self.correct().startswith("303"))
        self.assertTrue(
            self.correct(
                competent_person="Dana2520", reason="competent spelling2520"
            ).startswith("303")
        )

        # Blank location and no reason refused by name.
        refused = self.correct(location="", competent_person="Dana2520")
        self.assertIn("location is empty", refused)
        refused = self.correct(competent_person="Dana2520", reason="")
        self.assertIn("reason is empty", refused)

        page = self.get_ok(f"/fall-board/{self.pk()}")
        self.assertIn("Roof egde2520 north -&gt; Roof edge2520 north", page)
        self.assertIn("Danna2520 -&gt; Dana2520", page)
        self.assertIn("edge spelling2520", page)
        self.assertIn("competent spelling2520", page)
        self.assertIn("next due: 2027-01-11", page)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/fall-board.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["area_id"], "FA-2520")
        self.assertEqual(row["location"], "Roof edge2520 north")
        self.assertEqual(row["competent_person"], "Dana2520")
        self.assertEqual(row["status"], "check due today")
        self.assertEqual(row["next_due"], "2027-01-11")
        note = row["correction_note"]
        self.assertIn("Roof egde2520 north -> Roof edge2520 north", note)
        self.assertIn("Danna2520 -> Dana2520", note)
        self.assertIn("edge spelling2520", note)
        self.assertIn("competent spelling2520", note)


if __name__ == "__main__":
    unittest.main()
