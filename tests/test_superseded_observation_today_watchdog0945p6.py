"""A superseded round's open observation is not named twice on Today.

Hand first, today 2027-01-11:
- Round 1 inspected 2027-01-08, open observation observed
  2027-01-08: age 3 days, live open observations 1.
- Submit, return, resubmit: version 2 carries a copy, version 1
  is superseded read-only. Live open observations still 1, named
  exactly once on Today, open 3 days.
- Control round inspected 2027-01-09, open observation observed
  2027-01-09: age 2 days, named once. Total named 2.
- Return version 2 and close its copy: live open 1, the guardrail
  observation absent from Today.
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


class SupersededObservationTodayWatchdog0945P6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha0945P6", **SITE})
        self.round("2027-01-08", "Deck0945P6")
        self.obs(1, "2027-01-08", "Guardrail pin missing0945P6")
        self.round("2027-01-09", "Yard0945P6")
        self.obs(2, "2027-01-09", "Housekeeping0945P6")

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

    def round(self, day: str, area: str) -> None:
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": day,
                "inspector": "Nadia0945P6",
                "area": area,
                "status": "done",
                "notes": "",
            },
        )

    def obs(self, round_id: int, day: str, description: str) -> int:
        self.post_ok(
            f"/inspections/{round_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": "Nadia0945P6",
                "location": "Deck edge0945P6",
                "severity": "high",
                "description": description,
            },
        )
        return int(self.sql("SELECT MAX(id) FROM observations")[0][0])

    def test_superseded_copy_not_named_twice_on_today(self) -> None:
        today = self.get_ok("/")
        self.assertEqual(today.count("Guardrail pin missing0945P6"), 1)
        self.assertIn("open 3 days", today)
        self.assertEqual(today.count("Housekeeping0945P6"), 1)
        self.assertIn("open 2 days", today)

        self.post_ok("/inspections/1/submit", {"submitted_by": "Nadia0945P6"})
        self.post_ok(
            "/inspections/1/return",
            {"reason": "Photos missing0945P6", "returned_by": "Mona0945P6"},
        )
        self.post_ok("/inspections/1/resubmit", {"submitted_by": "Nadia0945P6"})
        self.assertEqual(
            self.sql(
                "SELECT version, review_status FROM inspections "
                "WHERE round_id=1 OR id=1 ORDER BY version"
            ),
            [(1, "superseded"), (2, "submitted")],
        )

        today = self.get_ok("/")
        self.assertEqual(today.count("Guardrail pin missing0945P6"), 1)
        self.assertIn("open 3 days", today)
        self.assertEqual(today.count("Housekeeping0945P6"), 1)

        version_two = int(self.sql("SELECT id FROM inspections WHERE version=2")[0][0])
        self.post_ok(
            f"/inspections/{version_two}/return",
            {"reason": "Pin fixed0945P6", "returned_by": "Mona0945P6"},
        )
        copy_id = int(
            self.sql(
                "SELECT MAX(id) FROM observations "
                "WHERE description='Guardrail pin missing0945P6'"
            )[0][0]
        )
        self.post_ok(
            f"/observations/{copy_id}/close",
            {"closure_note": "Pin refitted0945P6"},
        )
        today = self.get_ok("/")
        self.assertNotIn("Guardrail pin missing0945P6", today)
        self.assertEqual(today.count("Housekeeping0945P6"), 1)


if __name__ == "__main__":
    unittest.main()
