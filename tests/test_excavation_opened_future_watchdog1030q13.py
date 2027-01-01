"""An excavation opened tomorrow is refused; opened today stands.

Hand calculation first (today pinned 2027-01-11, site opened
2027-01-04):
- EX1030Q13 north trench, depth 6.5, shoring, opened 2027-01-12
  (tomorrow, the one-day typo): refused naming 2027-01-12 and
  2027-01-11; excavation rows 0.
- Same excavation opened 2027-01-11 (today): stands; rows 1.
- Inspection of it dated 2027-01-11, safe_to_enter: stands;
  inspections 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

EXCAVATION = {
    "excavation_id": "EX1030Q13",
    "site_id": "1",
    "location": "North trench1030Q13",
    "depth_feet": "6.5",
    "protective_system": "shoring",
    "system_detail": "hydraulic shores",
    "notes": "",
}


class ExcavationOpenedFutureWatchdog1030Q13Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Trench Site1030Q13",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_opened_tomorrow_refused_opened_today_stands(self) -> None:
        _status, _h, body = self.c.post(
            "/excavations", {**EXCAVATION, "opened_date": "2027-01-12"}
        )
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM excavations"), [(0,)])

        status, _h, body = self.c.post(
            "/excavations", {**EXCAVATION, "opened_date": "2027-01-11"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(
            self.sql("SELECT excavation_id, opened_date FROM excavations"),
            [("EX1030Q13", "2027-01-11")],
        )
        pk = int(self.sql("SELECT id FROM excavations")[0][0])
        status, _h, body = self.c.post(
            f"/excavations/{pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Dana1030Q13",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavation_inspections"), [(1,)]
        )


if __name__ == "__main__":
    unittest.main()
