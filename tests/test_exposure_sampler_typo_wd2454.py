"""Exposure sampler name typo corrected from the screen (wd2454).

Hand expectation, written before running. Today 2027-01-11.
EX-2454 silica sampled 2027-01-08 by "Lba2454" (typo for
Lab2454): measured 45 ug/m3 against entered limit 50 ug/m3
= 90.00% of limit, under limit. Correcting the sampler with
a reason names old and new in history, detail carries
Lab2454, and 45/50 = 90.00% stands. A blank sampler is
refused and nothing changes.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class ExposureSamplerTypoWd2454Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", dict(SITE_ANSWERS, name="Alpha Yard2454"))
        site_id = int(self.sql("SELECT id FROM sites")[0][0])
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-2454",
                "site_id": str(site_id),
                "agent": "Respirable crystalline silica2454",
                "task_area": "Cutting bay2454",
                "sampled_date": "2027-01-08",
                "sampled_by": "Lba2454",
                "worker_or_area": "Saw operator2454",
                "measured_value": "45",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "entered by manager2454",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM exposure_samples")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def correct(self, sampler: str) -> tuple[str, Any, str]:
        return self.c.post(
            f"/exposure/{self.pk}",
            {
                "form": "correct",
                "sampled_by": sampler,
                "measured_value": "45",
                "limit_value": "50",
                "reason": "sampler name typed wrong2454",
                "actor": "Sara2454",
                "event_date": "2027-01-11",
            },
        )

    def test_sampler_typo_corrected_values_stand(self) -> None:
        status, _h, body = self.correct("Lab2454")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

        status, _h, body = self.c.request("GET", f"/exposure/{self.pk}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("sampled by Lab2454", body)
        self.assertIn("Lba2454 -&gt; Lab2454", body)
        self.assertIn("90.00% of limit", body)

        status, _h, body = self.correct("")
        self.assertIn("sampled_by is empty", body)
        status, _h, body = self.c.request("GET", f"/exposure/{self.pk}")
        self.assertIn("sampled by Lab2454", body)


if __name__ == "__main__":
    unittest.main()
