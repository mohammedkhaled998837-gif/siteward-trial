"""Finishing an inspection round twice is refused the second time.

Hand numbers first (today 2027-01-11, site opened 2027-01-04):
- Round A planned 2027-01-10: finish stands, status done, exactly
  1 audit 'finished' event.
- Finish A again (double submit / stale page): refused naming it
  already done, status stays done, finished events stay 1 — the
  recorded finish is not recorded twice.
- Round B created already done 2027-01-09: finish is refused the
  same way, finished events stay 1.
- Round C planned 2027-01-11: finish stands, status done, finished
  events become 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionFinishTwiceTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1540S10",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def round_pk(self, when: str, status: str) -> int:
        code, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": when,
                "inspector": "Nadia1540S10",
                "area": "Deck1540S10",
                "status": status,
            },
        )
        self.assertTrue(code.startswith("303"), (code, body[-400:]))
        return int(
            self.sql("SELECT id FROM inspections WHERE inspection_date=?", (when,))[0][
                0
            ]
        )

    def finished_events(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='inspection' "
                "AND event='finished'"
            )[0][0]
        )

    def test_finish_twice_refused_and_created_done_refused(self) -> None:
        round_a = self.round_pk("2027-01-10", "planned")
        code, _h, _body = self.c.post(f"/inspections/{round_a}", {"form": "finish"})
        self.assertTrue(code.startswith("303"), code)
        self.assertEqual(
            self.sql("SELECT status FROM inspections WHERE id=?", (round_a,)),
            [("done",)],
        )
        self.assertEqual(self.finished_events(), 1)

        _code, _h, body = self.c.post(f"/inspections/{round_a}", {"form": "finish"})
        self.assertIn("already done", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT status FROM inspections WHERE id=?", (round_a,)),
            [("done",)],
        )
        self.assertEqual(self.finished_events(), 1)

        round_b = self.round_pk("2027-01-09", "done")
        _code, _h, body = self.c.post(f"/inspections/{round_b}", {"form": "finish"})
        self.assertIn("already done", body)
        self.assertEqual(self.finished_events(), 1)

        round_c = self.round_pk("2027-01-11", "planned")
        code, _h, _body = self.c.post(f"/inspections/{round_c}", {"form": "finish"})
        self.assertTrue(code.startswith("303"), code)
        self.assertEqual(
            self.sql("SELECT status FROM inspections WHERE id=?", (round_c,)),
            [("done",)],
        )
        self.assertEqual(self.finished_events(), 2)
