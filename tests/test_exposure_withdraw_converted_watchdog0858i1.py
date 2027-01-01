"""Withdrawing a converted exposure sample is refused.

Hand expectation first (today 2027-01-11): EX-0858I1 measured 62
against entered limit 50 is 124.00% of limit, over, live 1. Converted
to action #1 due 2027-01-20 (open 1). Withdrawing the sample then
would leave that open action with a withdrawn source, so it is
refused naming the sample and the action; withdrawn stays 0 and no
withdrawn history line is written. A second, unconverted sample
EX-0858I1B at 40/50 = 80.00% still withdraws normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SAMPLE = {
    "sample_id": "EX-0858I1",
    "site_id": "1",
    "agent": "Respirable crystalline silica",
    "task_area": "Cutting bay 0858I1",
    "sampled_date": "2027-01-06",
    "sampled_by": "Lab0858I1",
    "worker_or_area": "Saw operator 0858I1",
    "measured_value": "62",
    "unit": "ug/m3",
    "limit_value": "50",
    "limit_basis": "Entered limit 0858I1",
    "averaging_period": "8-hour TWA",
    "notes": "",
}
WITHDRAW = {
    "form": "withdraw",
    "reason": "Pump fault, sample void 0858I1",
    "actor": "Dina0858I1",
    "event_date": "2027-01-11",
}


class ExposureWithdrawConvertedWatchdog0858I1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0858I1",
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
        status, _h, body = self.c.post("/exposure", SAMPLE)
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/exposure/1",
            {
                "form": "convert",
                "title": "Ventilation 0858I1",
                "owner": "Nadia0858I1",
                "due_date": "2027-01-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_converted_sample_cannot_be_withdrawn(self) -> None:
        self.assertEqual(
            self.sql("SELECT withdrawn, action_id FROM exposure_samples"),
            [(0, 1)],
        )
        self.assertEqual(
            self.sql("SELECT status, due_date FROM actions"),
            [("open", "2027-01-20")],
        )
        status, _h, body = self.c.post("/exposure/1", WITHDRAW)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("EX-0858I1", body)
        self.assertIn("action #1", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM exposure_samples"), [(0,)])
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM exposure_history WHERE event='withdraw'"),
            [(0,)],
        )

        # Control: an unconverted sample still withdraws.
        status, _h, body = self.c.post(
            "/exposure",
            dict(SAMPLE, sample_id="EX-0858I1B", measured_value="40"),
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post("/exposure/2", WITHDRAW)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT sample_id, withdrawn FROM exposure_samples ORDER BY id"),
            [("EX-0858I1", 0), ("EX-0858I1B", 1)],
        )


if __name__ == "__main__":
    unittest.main()
