"""QUEUE job 17: expired training and missing toolbox attendance
stay on the morning list (Today) until an outcome is recorded.

Hand calculation first (today 2027-01-11):
- Training TR-2334, worker E1 Sara Mansour, forklift evaluation,
  expiry 2027-01-09: expired 2 days ago. Today must name Sara,
  the topic and 2027-01-09. TR-2335 (Omar, expiry 2027-06-01)
  is current and must not be named as expired. Recording a
  retraining for Sara on 2027-01-11 (TR-2336, expiry 2030-01-11)
  supersedes TR-2334 and removes it from Today.
- Toolbox talk 2027-01-08 at Alpha Yard, "Ladder safety",
  roster Sara + Omar, Sara present, Omar Adel missing: Today
  must name Omar with the talk date and topic. Correcting the
  attendance to present (signed late) removes him.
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


class TrainingToolboxMorningWd2334Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
            },
        )
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E1,Sara Mansour,Operator,Alpha Yard,2025-01-01,employee\n"
            b"E2,Omar Adel,Hand,Alpha Yard,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        training = (
            HEADER + "TR-2334,E1,forklift evaluation,1910.178(l),2024-01-09,"
            "Evaluator B,osha_calendar,2027-01-09,,,evaluation record\n"
            + "TR-2335,E2,forklift evaluation,1910.178(l),2024-06-01,"
            "Evaluator B,osha_calendar,2027-06-01,,,evaluation record\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t.csv", training.encode())},
        )
        self.assertIn("2 imported", body)
        # Toolbox: Sara present, Omar missing.
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-08",
                "topic": "Ladder safety",
                "presenter": "Nadia",
                "notes": "Three points of contact",
                "attendee_1": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))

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

    def test_expired_and_missing_named_on_today_until_outcome(self) -> None:
        training = self.get_ok("/training")
        self.assertIn("expired: 1", training)

        today = self.get_ok("/")
        self.assertIn("Expired training", today)
        self.assertIn("Sara Mansour", today)
        self.assertIn("forklift evaluation", today)
        self.assertIn("2027-01-09", today)
        self.assertIn("2 days", today)
        self.assertNotIn("TR-2335", today)
        self.assertIn("Toolbox attendance missing", today)
        self.assertIn("Omar Adel", today)
        self.assertIn("Ladder safety", today)
        self.assertIn("2027-01-08", today)

        # Retraining supersedes the expired record: off Today.
        renewal = (
            HEADER + "TR-2336,E1,forklift evaluation,1910.178(l),2027-01-11,"
            "Evaluator B,osha_calendar,2030-01-11,,,evaluation record\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t2.csv", renewal.encode())},
        )
        self.assertIn("1 imported", body)
        today = self.get_ok("/")
        self.assertNotIn("TR-2334", today)
        self.assertIn("Omar Adel", today)

        # Attendance corrected to present: off Today.
        self.post_ok(
            "/toolbox/1/correct",
            {
                "topic": "Ladder safety",
                "presenter": "Nadia",
                "notes": "Three points of contact",
                "reason": "Omar signed late",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        today = self.get_ok("/")
        self.assertNotIn("Omar Adel", today)


if __name__ == "__main__":
    unittest.main()
