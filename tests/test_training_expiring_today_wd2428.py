"""Training expiring today stays named on Today.

Hand calculation first (today 2027-01-11):
- TR-2428 Sara2428 forklift expiry 2027-01-11: expiring today,
  named on Today, not yet expired.
- TR-2429 Omar2429 expiry 2027-01-12: tomorrow, not named.
- TR-2430 Lina2430 expiry 2027-01-10: expired 1 day ago, named
  in the expired card only.
Retraining Sara on 2027-01-11 (expiry 2030-01-11) supersedes
TR-2428 and clears only her; reopening keeps the card.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
    "trigger_event,trigger_date,evidence\n"
)


class TrainingExpiringTodayWd2428Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning2428 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2428",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2428",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2428A,Sara2428,Operator,Alpha Yard2428,2025-01-01,employee\n"
            b"E2428B,Omar2429,Hand,Alpha Yard2428,2025-01-01,employee\n"
            b"E2428C,Lina2430,Hand,Alpha Yard2428,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        training = (
            HEADER + "TR-2428,E2428A,forklift evaluation,1910.178(l),2024-01-11,"
            "Evaluator2428,osha_calendar,2027-01-11,,,evaluation record\n"
            + "TR-2429,E2428B,forklift evaluation,1910.178(l),2024-01-12,"
            "Evaluator2428,osha_calendar,2027-01-12,,,evaluation record\n"
            + "TR-2430,E2428C,forklift evaluation,1910.178(l),2024-01-10,"
            "Evaluator2428,osha_calendar,2027-01-10,,,evaluation record\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t.csv", training.encode())},
        )
        self.assertIn("3 imported", body)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def test_training_expiring_today_named(self) -> None:
        today = self.get_ok("/")
        self.assertIn("Training expiring today", today)
        self.assertIn("TR-2428", today)
        self.assertIn("Sara2428", today)
        self.assertIn("expires today", today)
        self.assertNotIn("TR-2429", today)
        # Lina is expired, in her own card, 1 day ago.
        self.assertIn("Expired training", today)
        self.assertIn("TR-2430", today)
        self.assertIn("1 day ago", today)

        # Reopening the app keeps it named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/")
        self.assertIn("TR-2428", today)

        # Retraining supersedes it: off Today, Lina stays.
        renewal = (
            HEADER + "TR-2431,E2428A,forklift evaluation,1910.178(l),2027-01-11,"
            "Evaluator2428,osha_calendar,2030-01-11,,,evaluation record\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t2.csv", renewal.encode())},
        )
        self.assertIn("1 imported", body)
        today = self.get_ok("/")
        self.assertNotIn("TR-2428", today)
        self.assertNotIn("Sara2428", today)
        self.assertIn("TR-2430", today)


if __name__ == "__main__":
    unittest.main()
