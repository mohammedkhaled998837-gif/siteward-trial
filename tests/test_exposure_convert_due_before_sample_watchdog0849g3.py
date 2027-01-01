"""Exposure convert: action due before the sample is refused.

Hand calculation first (today 2027-01-11):
- Site Alpha0849G3 opened 2026-12-01.
- Sample EX-0849G3 sampled 2027-01-06, measured 62, entered limit
  50 -> 62/50 = 124.00% of limit, over limit, convertible.
- Convert due 2027-01-05 (one day before the sample): refused
  naming due 2027-01-05 and sampled 2027-01-06; actions = 0,
  sample action_id stays empty, converted history rows = 0.
- Control convert due 2027-01-06 (same day as the sample):
  allowed; actions = 1, sample linked, converted history = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureConvertDueBeforeSampleTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0849G3",
                "street_address": "9 Dock Rd",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/exposure",
            {
                "sample_id": "EX-0849G3",
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay",
                "sampled_date": "2027-01-06",
                "sampled_by": "Lab0849G3",
                "worker_or_area": "Saw operator",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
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

    def convert(self, due: str) -> tuple[str, str]:
        pk = self.sql("SELECT id FROM exposure_samples WHERE sample_id='EX-0849G3'")[0][
            0
        ]
        status, _h, body = self.c.post(
            f"/exposure/{pk}",
            {
                "form": "convert",
                "title": "Wet cutting controls0849G3",
                "owner": "Mona0849G3",
                "due_date": due,
            },
        )
        return str(status), str(body)

    def test_due_before_sample_refused_same_day_allowed(self) -> None:
        status, body = self.convert("2027-01-05")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        self.assertEqual(
            self.sql(
                "SELECT action_id FROM exposure_samples WHERE sample_id='EX-0849G3'"
            ),
            [(None,)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM exposure_history WHERE event='converted'"),
            [(0,)],
        )

        status, body = self.convert("2027-01-06")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM exposure_samples "
                "WHERE sample_id='EX-0849G3' AND action_id IS NOT NULL"
            ),
            [(1,)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM exposure_history WHERE event='converted'"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
