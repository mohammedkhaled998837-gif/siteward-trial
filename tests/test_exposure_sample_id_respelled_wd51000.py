"""Respelled exposure sample ID refused at create and import.

Hand calculation first (today 2027-01-11):
- "EX 51000" silica 62 against entered limit 50 = 124.00%, over.
  Live 1, over 1.
- A different measurement (noise 40 against 50 = 80.00%) under
  "EX  51000" (double space) is the same sample ID respelled:
  refused naming "EX 51000", nothing saved, live/over stay 1/1.
- The same measurement under "EX 51001" stands: live 2, over 1,
  under 1.
- Lab CSV row "ex 51000" imports 0 naming line 2; a file with
  "EX 51002" then "EX  51002" imports 0 naming line 3. Live
  stays 2 after both.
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
    "sample_id;site;agent;task_area;sampled_date;sampled_by;"
    "worker_or_area;measured_value;unit;limit_value;limit_basis;"
    "averaging_period;notes"
)


class ExposureSampleIdRespelledWd51000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site51000",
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
            "sample_id": "EX 51000",
            "site_id": "1",
            "agent": "Respirable crystalline silica",
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-06",
            "sampled_by": "Lab51000",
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

    def noise(self, sample_id: str) -> dict[str, str]:
        return self.fields(
            sample_id=sample_id,
            agent="Noise",
            task_area="Yard",
            worker_or_area="Area",
            measured_value="40",
            unit="dBA",
            limit_basis="29 CFR 1926.52, entered by manager",
            averaging_period="8-hour",
        )

    def import_csv(self, rows: list[str]) -> tuple[str, str]:
        text = HEADER + "\n" + "\n".join(rows) + "\n"
        status, _h, body = self.c.post(
            "/exposure/import",
            {"encoding": "utf-8"},
            files={"file": ("lab.csv", text.encode("utf-8"))},
        )
        return status, str(body)

    def csv_row(self, sample_id: str, measured: str) -> str:
        return (
            f"{sample_id};Week Site51000;Noise;Yard;2027-01-07;Lab51000;"
            f"Area;{measured};dBA;50;29 CFR 1926.52;8-hour;"
        )

    def test_respelled_sample_id_refused_counts_stand(self) -> None:
        self.post_ok("/exposure", self.fields())
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("124.00% of limit", body)

        status, _h, refused = self.c.post("/exposure", self.noise("EX  51000"))
        self.assertTrue(status.startswith("400"), (status, refused[-400:]))
        self.assertIn("EX 51000", refused)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(1,)])
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)

        self.post_ok("/exposure", self.noise("EX 51001"))
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 2", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("under limit: 1", body)
        self.assertIn("80.00% of limit", body)

        status, refused = self.import_csv([self.csv_row("ex 51000", "41")])
        self.assertTrue(status.startswith("400"), (status, refused[-400:]))
        self.assertIn("0 imported", refused)
        self.assertIn("Line 2", refused)
        self.assertIn("EX 51000", refused)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(2,)])

        status, refused = self.import_csv(
            [self.csv_row("EX 51002", "42"), self.csv_row("EX  51002", "43")]
        )
        self.assertTrue(status.startswith("400"), (status, refused[-400:]))
        self.assertIn("0 imported", refused)
        self.assertIn("Line 3", refused)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(2,)])
        self.assertIn("Live samples: 2", self.get_ok("/exposure"))


if __name__ == "__main__":
    unittest.main()
