"""Identical live inspection round resubmitted is refused.

Hand calculation first (today 2027-01-11):
- Round 2027-01-08, inspector Mona17000, area Deck17000, done,
  notes Weekly17000: live rounds 1.
- The same round sent again (inspector typed mona17000, area
  typed with extra spaces) must be refused naming Mona17000 and
  2027-01-08, and live rounds stay 1: one round is not two.
- A different inspector Omar17000, same date and area, is a real
  second round: live 2.
- Withdraw the first round (entered twice17000): live 1.
  Re-recording the identical Mona17000 round then stands,
  because a withdrawn round does not block: live 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionDuplicateWd17000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Inspection Site17000",
                "street_address": "1 Inspection Way",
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
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def live(self) -> int:
        return self.sql("SELECT COUNT(*) FROM inspections WHERE withdrawn=0")[0][0]

    def record(self, **over):
        fields = {
            "site_id": "1",
            "inspection_date": "2027-01-08",
            "inspector": "Mona17000",
            "area": "Deck17000",
            "status": "done",
            "notes": "Weekly17000",
        }
        fields.update(over)
        return self.c.post("/inspections", fields)

    def test_identical_live_round_refused_counts_stand(self) -> None:
        status, headers, body = self.record()
        self.assertTrue(status.startswith("303"), (status, body))
        first = int(headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(self.live(), 1)

        status, _h, body = self.record(inspector="mona17000", area=" Deck17000 ")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Mona17000", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live(), 1)

        status, _h, body = self.record(inspector="Omar17000")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 2)

        status, _h, body = self.c.post(
            f"/inspections/{first}/withdraw",
            {"reason": "entered twice17000"},
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 1)

        status, _h, body = self.record()
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 2)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM inspections WHERE withdrawn=1"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
