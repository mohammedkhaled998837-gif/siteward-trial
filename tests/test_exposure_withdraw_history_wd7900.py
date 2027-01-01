"""Exposure sample withdraw/restore history on list and CSV (wd7900).

Hand calculation first (today 2027-01-11):
- EX-7900 silica measured 62 against entered limit 50:
  62*100/50 = 124.00% of limit, over; live 1, over 1.
- Withdrawn 2027-01-09, reason entered-twice7900 by Mona7900:
  live 0.
- Restored 2027-01-10, reason lab-confirmed7900 by Omar7900:
  live 1 and over 1 again, counted once at 124.00%. The list
  and the CSV correction note must still name both events with
  reason, actor, and date, so the restored sample never reads
  as never withdrawn outside its detail page.
- Withdrawn again, reason wrong-area7900 by Mona7900: status
  withdrawn, and all three events stay named on list and CSV.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureWithdrawHistoryWd7900Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "North7900",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-7900",
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay",
                "sampled_date": "2027-01-06",
                "sampled_by": "Lab7900",
                "worker_or_area": "Saw operator",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM exposure_samples WHERE sample_id='EX-7900'")[0][0]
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

    def event(self, form: str, reason: str, actor: str, day: str) -> None:
        self.post_ok(
            f"/exposure/{self.pk}",
            {"form": form, "reason": reason, "actor": actor, "event_date": day},
        )

    def csv_row(self) -> dict[str, str]:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/exposure.csv"))))
        self.assertEqual(len(rows), 1, rows)
        return rows[0]

    def test_withdraw_restore_stay_named_on_list_and_csv(self) -> None:
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("124.00% of limit", body)

        self.event("withdraw", "entered-twice7900", "Mona7900", "2027-01-09")
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 0", body)

        self.event("restore", "lab-confirmed7900", "Omar7900", "2027-01-10")
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", body)
        self.assertIn("over limit: 1", body)
        self.assertIn("124.00% of limit", body)
        for needle in (
            "entered-twice7900",
            "Mona7900",
            "2027-01-09",
            "lab-confirmed7900",
            "Omar7900",
            "2027-01-10",
        ):
            self.assertIn(needle, body)
        row = self.csv_row()
        self.assertEqual(row["status"], "over limit")
        self.assertEqual(row["percent_of_limit"], "124.00")
        for needle in (
            "entered-twice7900",
            "Mona7900",
            "2027-01-09",
            "lab-confirmed7900",
            "Omar7900",
            "2027-01-10",
        ):
            self.assertIn(needle, row["correction_note"])

        self.event("withdraw", "wrong-area7900", "Mona7900", "2027-01-11")
        body = self.get_ok("/exposure")
        self.assertIn("Live samples: 0", body)
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        for needle in (
            "entered-twice7900",
            "lab-confirmed7900",
            "wrong-area7900",
        ):
            self.assertIn(needle, body)
            self.assertIn(needle, row["correction_note"])
