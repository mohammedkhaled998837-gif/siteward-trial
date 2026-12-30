"""Exposure sample dated after today is refused by name.

Hand expectation first (today 2027-01-11, month closing): a silica
sample measured 75 against the entered limit 50 is 150.00% of limit,
over limit. Dated 2027-01-12 -- tomorrow, the usual one-day typo --
it records a measurement nobody has taken yet and counts as a live
over-limit sample. It must be refused naming sampled_date and today,
nothing saved. The same sample dated today, 2027-01-11, is accepted
and stored once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FORM = {
    "sample_id": "EXP-2027-01",
    "site_id": "1",
    "agent": "Silica",
    "task_area": "Cutting bay",
    "sampled_by": "Dana Safety",
    "worker_or_area": "Saw operator",
    "measured_value": "75",
    "unit": "ug/m3",
    "limit_value": "50",
    "limit_basis": "29 CFR 1926.1153 as cited by manager",
    "averaging_period": "8-hour TWA",
    "notes": "",
}


class ExposureSampledFutureReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Exposure Site Reader2",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_tomorrow_sample_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/exposure", dict(FORM, sampled_date="2027-01-12")
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("sampled_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples")[0][0], 0)

        status, _h, body = self.c.post(
            "/exposure", dict(FORM, sampled_date="2027-01-11")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT sample_id, sampled_date FROM exposure_samples"),
            [("EXP-2027-01", "2027-01-11")],
        )


if __name__ == "__main__":
    unittest.main()
