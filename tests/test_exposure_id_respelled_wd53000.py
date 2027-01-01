"""Respelled exposure sample ID is refused, counts stand.

Hand calculation first (today 2027-01-11):
- "EX 53000" silica 62 against entered limit 50 = 124.00%, over.
  Live 1, over 1.
- A different sample as "ex  53000" (lowercase, double space),
  measured 40 = 80.00%, must be refused naming standing
  "EX 53000"; live/over stay 1/1. Content differs, so only the
  ID guard can refuse it.
- "EX 53001" measured 40 stands: live 2, over 1, under 1.
- CSV import line 2 "EX  53001" respelled, line 3 new: 0
  imported, line named, live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "sample_id,site,agent,task_area,sampled_date,sampled_by,"
    "worker_or_area,measured_value,unit,limit_value,limit_basis,"
    "averaging_period,notes"
)


class ExposureIdRespelledWd53000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site53000",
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

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def fields(self, **over: str) -> dict[str, str]:
        values = {
            "sample_id": "EX 53000",
            "site_id": "1",
            "agent": "Respirable crystalline silica",
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-06",
            "sampled_by": "Lab53000",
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

    def test_respelled_sample_id_refused_counts_stand(self) -> None:
        self.post_ok("/exposure", self.fields())
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("124.00% of limit", body)

        status, _h, refused = self.c.post(
            "/exposure",
            self.fields(sample_id="ex  53000", measured_value="40"),
        )
        self.assertTrue(status.startswith("400"), (status, refused[-400:]))
        self.assertIn("EX 53000", refused)
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)

        self.post_ok(
            "/exposure",
            self.fields(sample_id="EX 53001", measured_value="40"),
        )
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 2", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("under limit: 1", body)
        self.assertIn("80.00% of limit", body)

        lab = (
            HEADER + "\n"
            "EX  53001,Week Site53000,Silica,Bay,2027-01-07,Lab53000,"
            "Operator,30,ug/m3,50,29 CFR 1926.1153,8-hour TWA,\n"
            "EX 53002,Week Site53000,Noise,Yard,2027-01-07,Lab53000,"
            "Area,88,dBA,90,29 CFR 1926.52,8-hour,\n"
        ).encode()
        status, _h, refused = self.c.post(
            "/exposure/import",
            {"encoding": "utf-8"},
            files={"file": ("lab.csv", lab)},
        )
        self.assertTrue(status.startswith("400"), (status, refused[-400:]))
        self.assertIn("0 imported", refused)
        self.assertIn("Line 2", refused)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(2,)])
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 2", body)


if __name__ == "__main__":
    unittest.main()
