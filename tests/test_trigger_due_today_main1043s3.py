"""Trigger-due training is named on Today until retraining.

Hand calculation first (today 2027-01-11; site Alpha1043S3 opened
2026-12-01; workers W1043S3-A/B/C hired 2026-12-01; all trained
2026-06-01):
- TR1043S3-A trigger, event "equipment changed1043s3" on
  2027-01-05: trigger-due, 6 days ago, named on Today.
- TR1043S3-B card_expiry, expiry 2027-01-08 (control: named
  expired, 3 days ago).
- TR1043S3-C owner_review, review date 2027-02-01 (control: not
  named).
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class TriggerDueTodayMain1043S3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1043S3",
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
                f"W1043S3-{letter},Worker1043S3{letter},Hand,"
                "Alpha1043S3,2026-12-01,employee\n"
                for letter in "ABC"
            )
        )
        body = self.import_csv("/import/roster", roster)
        self.assertTrue("3 imported" in body or "imported: 3" in body, body[-600:])

    def tearDown(self) -> None:
        os.unlink(self.db)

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

    def test_trigger_due_named_on_today(self) -> None:
        header = (
            "record_id,worker_id,topic,standard,training_date,"
            "trainer_or_evaluator,expiry_kind,"
            "expiry_or_review_date,trigger_event,trigger_date,"
            "evidence\n"
        )
        body = self.import_csv(
            "/training/import",
            header + "TR1043S3-A,W1043S3-A,signal1043s3,1926.1428,"
            "2026-06-01,Org1043S3,trigger,,equipment changed1043s3,"
            "2027-01-05,card a\n"
            "TR1043S3-B,W1043S3-B,forklift1043s3,1910.178(l),"
            "2026-06-01,Org1043S3,card_expiry,2027-01-08,,,card b\n"
            "TR1043S3-C,W1043S3-C,scaffold1043s3,1926.454,"
            "2026-06-01,Org1043S3,owner_review,2027-02-01,,,card c\n",
        )
        self.assertTrue("3 imported" in body, body[-600:])

        today = self.get_ok("/")
        self.assertIn("Expired training", today)
        self.assertIn("TR1043S3-B", today)
        self.assertIn("TR1043S3-A", today)
        self.assertIn("Worker1043S3A", today)
        self.assertIn("equipment changed1043s3", today)
        self.assertIn("2027-01-05", today)
        self.assertIn("6 days ago", today)
        self.assertNotIn("TR1043S3-C", today)
