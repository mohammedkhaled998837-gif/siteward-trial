"""QUEUE job 28: training certificate expires while the worker is
assigned to permit work; Today names the open permit assignment.

Hand calculation first (today 2027-01-11):
- Sara2383 (E2383A) forklift evaluation expiry 2027-01-09:
  expired 2 days ago. She is assigned on open permit PT-2383
  (lifting, Alpha Yard2383, 2027-01-10T08:00 to
  2027-01-12T16:00, workers E2383A;E2383B).
- Omar2383 (E2383B) expiry 2027-06-01 is current, same permit,
  and must not be named as expired.
Today's expired-training line must name Sara2383, the expiry and
the PT-2383 assignment until an outcome is recorded; reopening
the app keeps it. Retraining Sara on 2027-01-11 (expiry
2030-01-11) supersedes the expired record and clears only her.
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


class TrainingPermitMorningWd2383Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning2383 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2383",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2383",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2383", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2383A,Sara2383,Operator,Alpha Yard2383,2025-01-01,employee\n"
            b"E2383B,Omar2383,Hand,Alpha Yard2383,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        training = (
            HEADER + "TR-2383,E2383A,forklift evaluation,1910.178(l),2024-01-09,"
            "Evaluator2383,osha_calendar,2027-01-09,,,evaluation record\n"
            + "TR-2384,E2383B,forklift evaluation,1910.178(l),2024-06-01,"
            "Evaluator2383,osha_calendar,2027-06-01,,,evaluation record\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t.csv", training.encode())},
        )
        self.assertIn("2 imported", body)
        self.post_ok(
            "/permits",
            {
                "permit_id": "PT-2383",
                "type": "lifting",
                "site": "Alpha Yard2383",
                "location": "Bay 2383",
                "company_id": "Steel2383",
                "issued_by": "Lead2383",
                "starts_at": "2027-01-10T08:00",
                "ends_at": "2027-01-12T16:00",
                "workers": "E2383A;E2383B",
                "controls": "lift director present",
                "work_ended_at": "",
            },
        )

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

    def test_expired_training_names_open_permit_assignment(self) -> None:
        permits = self.get_ok("/permits")
        self.assertIn("PT-2383", permits)

        today = self.get_ok("/")
        self.assertIn("Expired training", today)
        self.assertIn("Sara2383", today)
        self.assertIn("2027-01-09", today)
        self.assertIn("2 days", today)
        self.assertIn("assigned to open permit PT-2383", today)
        self.assertNotIn("TR-2384", today)

        # Reopening the app keeps the assignment named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/")
        self.assertIn("assigned to open permit PT-2383", today)

        # Retraining supersedes the expired record: off Today.
        renewal = (
            HEADER + "TR-2385,E2383A,forklift evaluation,1910.178(l),2027-01-11,"
            "Evaluator2383,osha_calendar,2030-01-11,,,evaluation record\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t2.csv", renewal.encode())},
        )
        self.assertIn("1 imported", body)
        today = self.get_ok("/")
        self.assertNotIn("TR-2383", today)
        self.assertNotIn("Sara2383", today)


if __name__ == "__main__":
    unittest.main()
