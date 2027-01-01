"""A passed owner-review date counts expired, never current again.

Hand calculation first (horizon 30 days; site Alpha1024Q8 opened
2026-12-01; workers W1024Q8-A/B/C/D hired 2026-12-01; all trained
2026-06-01):
- TR1024Q8-A owner_review, review date 2027-01-08.
- TR1024Q8-B card_expiry, expiry 2027-01-08 (control).
- TR1024Q8-C owner_review, review date 2027-02-01.
- TR1024Q8-D trigger, event 2027-01-05 (control).
As of 2027-01-08 (0 days to A/B, 24 days to C, both within 30):
expired 0, expiring 3, trigger-due 1, current 0.
As of 2027-01-11 (A/B dates 3 days past, C in 21 days):
expired 2, expiring 1, trigger-due 1, current 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OwnerReviewPastWatchdog1024Q8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1024Q8",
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
        self.post_ok(
            "/settings",
            {"import_date_format": "DMY", "training_alert_horizon_days": "30"},
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\n"
            + "".join(
                f"W1024Q8-{letter},Worker1024Q8{letter},Hand,"
                "Alpha1024Q8,2026-12-01,employee\n"
                for letter in "ABCD"
            )
        )
        body = self.import_csv("/import/roster", roster)
        self.assertTrue("4 imported" in body or "imported: 4" in body, body[-600:])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def import_csv(self, path: str, text: str) -> str:
        status, _h, body = self.c.post(
            path,
            {"encoding": "utf-8"},
            files={"file": ("import.csv", text.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_passed_owner_review_date_is_expired(self) -> None:
        header = (
            "record_id,worker_id,topic,standard,training_date,"
            "trainer_or_evaluator,expiry_kind,"
            "expiry_or_review_date,trigger_event,trigger_date,"
            "evidence\n"
        )
        body = self.import_csv(
            "/training/import",
            header + "TR1024Q8-A,W1024Q8-A,fall protection1024q8,1926.503,"
            "2026-06-01,Org1024Q8,owner_review,2027-01-08,,,card a\n"
            "TR1024Q8-B,W1024Q8-B,forklift1024q8,1910.178(l),"
            "2026-06-01,Org1024Q8,card_expiry,2027-01-08,,,card b\n"
            "TR1024Q8-C,W1024Q8-C,scaffold1024q8,1926.454,"
            "2026-06-01,Org1024Q8,owner_review,2027-02-01,,,card c\n"
            "TR1024Q8-D,W1024Q8-D,signal1024q8,1926.1428,"
            "2026-06-01,Org1024Q8,trigger,,changed1024q8,"
            "2027-01-05,card d\n",
        )
        self.assertTrue("4 imported" in body, body[-600:])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records")[0][0], 4)

        body = self.get_ok("/training?asof=2027-01-08")
        self.assertIn("expired: 0", body)
        self.assertIn("expiring: 3", body)
        self.assertIn("trigger-due: 1", body)
        self.assertIn("current: 0", body)

        body = self.get_ok("/training?asof=2027-01-11")
        self.assertIn("expired: 2", body)
        self.assertIn("expiring: 1", body)
        self.assertIn("trigger-due: 1", body)
        self.assertIn("current: 0", body)
        self.assertIn("owner review", body)
