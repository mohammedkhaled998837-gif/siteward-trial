"""Identical live exposure sample under a new id is refused.

Hand calculation first (today 2027-01-11):
- EX-10000 silica 62 against entered limit 50 = 124.00%, over.
  Live 1, over 1.
- The identical sample resubmitted as EX-10000B (measured written
  62.0) must be refused naming EX-10000; live/over stay 1/1.
- A different sample the same day, measured 40 = 80.00%, stands:
  live 2, over 1, under 1.
- After EX-10000 is withdrawn, the identical sample recorded
  again stands (withdrawn does not block): live 2, over 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureDuplicateWd10000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site10000",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def fields(self, **over: str) -> dict[str, str]:
        values = {
            "sample_id": "EX-10000",
            "site_id": "1",
            "agent": "Respirable crystalline silica",
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-06",
            "sampled_by": "Lab10000",
            "worker_or_area": "Saw operator",
            "measured_value": "62",
            "unit": "ug/m3",
            "limit_value": "50",
            "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
            "averaging_period": "8-hour TWA",
            "notes": "",
        }
        values.update(over)
        return values

    def test_identical_live_sample_refused_counts_stand(self) -> None:
        self.post_ok("/exposure", self.fields())
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("124.00% of limit", body)

        status, _h, refused = self.c.post(
            "/exposure",
            self.fields(sample_id="EX-10000B", measured_value="62.0"),
        )
        self.assertTrue(status.startswith("400"), (status, refused[-400:]))
        self.assertIn("EX-10000", refused)
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)

        self.post_ok(
            "/exposure",
            self.fields(sample_id="EX-10000C", measured_value="40"),
        )
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 2", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("under limit: 1", body)
        self.assertIn("80.00% of limit", body)

        pk = int(
            self.sql("SELECT id FROM exposure_samples WHERE sample_id='EX-10000'")[0][0]
        )
        self.post_ok(
            f"/exposure/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice10000",
                "actor": "Mona10000",
                "event_date": "2027-01-10",
            },
        )
        self.post_ok("/exposure", self.fields(sample_id="EX-10000B"))
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 2", body)
        self.assertIn("over limit: 1", body)


if __name__ == "__main__":
    unittest.main()
