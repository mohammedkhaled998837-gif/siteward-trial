"""Open observations from earlier days stay named on Today.

Hand first, today 2027-01-11:
- "Guardrail pin missing2391" observed 2027-01-08, still open:
  open 3 days, named on Today with site and location.
- "Housekeeping2391" observed 2027-01-09, open 2 days, named.
- Observed today 2027-01-11: not yet aged, absent.
- A closed observation: absent.
Reopening keeps both named. Closing the first with a closure
note clears only it; the second stays open 2 days.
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


class ObservationMorningWd2391Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha Yard2391", **SITE})
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": "Nadia2391",
                "area": "Deck2391",
                "status": "done",
                "notes": "",
            },
        )
        self.first = self.obs("2027-01-08", "Guardrail pin missing2391")
        self.obs("2027-01-09", "Housekeeping2391")
        self.obs("2027-01-11", "Fresh2391")
        closed = self.obs("2027-01-08", "Closed2391")
        self.post_ok(f"/observations/{closed}/close", {"closure_note": "Fixed2391"})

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

    def obs(self, day: str, description: str) -> int:
        self.post_ok(
            "/inspections/1",
            {
                "form": "observation",
                "observed_date": day,
                "observer": "Nadia2391",
                "location": "Deck edge2391",
                "severity": "high",
                "description": description,
            },
        )
        return int(self.sql("SELECT MAX(id) FROM observations")[0][0])

    def test_open_observations_named_on_today_until_closed(self) -> None:
        today = self.get_ok("/")
        self.assertIn("Open observations", today)
        self.assertIn("Guardrail pin missing2391", today)
        self.assertIn("Alpha Yard2391", today)
        self.assertIn("Deck edge2391", today)
        self.assertIn("2027-01-08", today)
        self.assertIn("open 3 days", today)
        self.assertIn("Housekeeping2391", today)
        self.assertIn("open 2 days", today)
        self.assertNotIn("Fresh2391", today)
        self.assertNotIn("Closed2391", today)
        # Reopening the app keeps them named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/")
        self.assertIn("Guardrail pin missing2391", today)
        self.assertIn("Housekeeping2391", today)
        # Closing the first clears only it.
        self.post_ok(
            f"/observations/{self.first}/close",
            {"closure_note": "Pin refitted2391"},
        )
        today = self.get_ok("/")
        self.assertNotIn("Guardrail pin missing2391", today)
        self.assertIn("Housekeeping2391", today)
        self.assertIn("open 2 days", today)


if __name__ == "__main__":
    unittest.main()
