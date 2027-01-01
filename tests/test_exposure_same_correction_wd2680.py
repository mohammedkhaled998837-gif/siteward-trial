"""Exposure correction with recorded values refused (wd2680).

Worked figures first (today 2027-01-11): EX-2680 silica
sampled 2027-01-08 by Lab2680, measured 45 ug/m3 against
entered limit 50 ug/m3 = 90.00% of limit, under limit.
Submitting the correction form with the recorded values
(45, 50, Lab2680) must be refused by name and write no
history. A real correction to measured 40 = 80.00% writes
one corrected history line; resubmitting that same form is
refused and the history still holds one correction.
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


class ExposureSameCorrectionWd2680Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", dict(SITE_ANSWERS, name="Alpha Yard2680"))
        site_id = int(self.sql("SELECT id FROM sites")[0][0])
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-2680",
                "site_id": str(site_id),
                "agent": "Respirable crystalline silica2680",
                "task_area": "Cutting bay2680",
                "sampled_date": "2027-01-08",
                "sampled_by": "Lab2680",
                "worker_or_area": "Saw operator2680",
                "measured_value": "45",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "entered by manager2680",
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

    def correct(self, measured: str) -> tuple[str, Any, str]:
        return self.c.post(
            f"/exposure/{self.pk}",
            {
                "form": "correct",
                "sampled_by": "Lab2680",
                "measured_value": measured,
                "limit_value": "50",
                "reason": "lab report amended2680",
                "actor": "Sara2680",
                "event_date": "2027-01-11",
            },
        )

    def corrected_count(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM exposure_history WHERE event='corrected'")[
                0
            ][0]
        )

    def test_same_correction_refused_history_stands(self) -> None:
        _status, _h, body = self.correct("45")
        self.assertIn("already stands", str(body))
        self.assertEqual(self.corrected_count(), 0)

        status, _h, body = self.correct("40")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.corrected_count(), 1)
        _status, _h, body = self.c.request("GET", f"/exposure/{self.pk}")
        self.assertIn("80.00% of limit", str(body))

        _status, _h, body = self.correct("40")
        self.assertIn("already stands", str(body))
        self.assertEqual(self.corrected_count(), 1)
        _status, _h, body = self.c.request("GET", f"/exposure/{self.pk}")
        self.assertIn("80.00% of limit", str(body))


if __name__ == "__main__":
    unittest.main()
