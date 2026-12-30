"""Exposure percent with a tiny entered limit (reader round 19).

Hand calculation: measured 1 against an entered limit of 1e-999
is 1 / 1e-999 = 10**999 times the limit, so the percent of
limit is 100 * 10**999 = 10**1001, written at two decimals as
1 followed by 1001 zeros, then .00. The sample is over the
limit. Recording it must not break the register page that
prints the percent. Ordinary values keep their percent:
37.5 against 50 is 75.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureTinyLimitTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Yard",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, str(body)[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_sample(self, sample_id: str, measured: str, limit: str) -> str:
        status, _h, body = self.c.post(
            "/exposure",
            {
                "sample_id": sample_id,
                "site_id": "1",
                "agent": "silica",
                "task_area": "cutting",
                "sampled_date": "2026-12-01",
                "sampled_by": "Mona",
                "worker_or_area": "W1",
                "measured_value": measured,
                "unit": "ug/m3",
                "limit_value": limit,
                "limit_basis": "29 CFR 1926.1153",
                "averaging_period": "8h",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, str(body)[-400:]))
        return status

    def test_tiny_limit_percent_reads_exactly(self) -> None:
        self.post_sample("EX-ORDINARY", "37.5", "50")
        self.post_sample("EX-TINY", "1", "1e-999")
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT sample_id, measured_value, limit_value "
            "FROM exposure_samples ORDER BY id"
        ).fetchall()
        conn.close()
        self.assertEqual(
            rows,
            [("EX-ORDINARY", "37.5", "50"), ("EX-TINY", "1", "1e-999")],
        )
        status, _h, body = self.c.request("GET", "/exposure")
        self.assertTrue(status.startswith("200"), (status, str(body)[-400:]))
        self.assertIn("75.00% of limit", str(body))
        self.assertIn("1" + "0" * 1001 + ".00% of limit", str(body))
        self.assertIn("over limit: 1", str(body))
