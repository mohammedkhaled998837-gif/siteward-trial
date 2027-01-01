"""Owner-review training due/overdue is named on Today.

Hand calculation first (today 2027-01-11; site Alpha1043S2 opened
2026-12-01; workers hired 2026-12-01; all trained 2026-06-01):
- TR-1043S2A Sara1043S2 owner_review 2027-01-08: 3 days past,
  expired, named in the expired card as an owner review, 3 days ago.
- TR-1043S2B Omar1043S2 owner_review 2027-01-11: due today, named
  in the expiring-today card.
- TR-1043S2C Lina1043S2 owner_review 2027-01-12: tomorrow, absent.
- TR-1043S2D Petra1043S2 osha_calendar 2027-01-10: expired 1 day
  ago, named (control).
Retraining Sara (TR-1043S2E owner_review 2027-07-11, trained
2027-01-11) supersedes A: A leaves Today, B and D stay.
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


class OwnerReviewTodayMain1043Site2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1043S2",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/settings", {"import_date_format": "DMY"})
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\n"
            "E1043S2A,Sara1043S2,Hand,Alpha1043S2,2026-12-01,employee\n"
            "E1043S2B,Omar1043S2,Hand,Alpha1043S2,2026-12-01,employee\n"
            "E1043S2C,Lina1043S2,Hand,Alpha1043S2,2026-12-01,employee\n"
            "E1043S2D,Petra1043S2,Hand,Alpha1043S2,2026-12-01,employee\n"
        )
        body = self.import_csv("/import/roster", roster)
        self.assertIn("4 added", body)
        training = (
            HEADER + "TR-1043S2A,E1043S2A,fall protection1043s2,1926.503,"
            "2026-06-01,Org1043S2,owner_review,2027-01-08,,,card a\n"
            + "TR-1043S2B,E1043S2B,scaffold1043s2,1926.454,"
            "2026-06-01,Org1043S2,owner_review,2027-01-11,,,card b\n"
            + "TR-1043S2C,E1043S2C,signal1043s2,1926.1428,"
            "2026-06-01,Org1043S2,owner_review,2027-01-12,,,card c\n"
            + "TR-1043S2D,E1043S2D,forklift1043s2,1910.178(l),"
            "2026-06-01,Org1043S2,osha_calendar,2027-01-10,,,card d\n"
        )
        body = self.import_csv("/training/import", training)
        self.assertIn("4 imported", body)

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

    def test_owner_review_due_and_overdue_named_on_today(self) -> None:
        today = self.get_ok("/")
        self.assertIn("TR-1043S2A", today)
        self.assertIn("Sara1043S2", today)
        self.assertIn("owner review", today)
        self.assertIn("3 days ago", today)
        self.assertIn("TR-1043S2B", today)
        self.assertIn("Omar1043S2", today)
        self.assertNotIn("TR-1043S2C", today)
        self.assertIn("TR-1043S2D", today)
        self.assertIn("1 day ago", today)

        renewal = (
            HEADER + "TR-1043S2E,E1043S2A,fall protection1043s2,1926.503,"
            "2027-01-11,Org1043S2,owner_review,2027-07-11,,,card e\n"
        )
        body = self.import_csv("/training/import", renewal)
        self.assertIn("1 imported", body)
        today = self.get_ok("/")
        self.assertNotIn("TR-1043S2A", today)
        self.assertNotIn("Sara1043S2", today)
        self.assertIn("TR-1043S2B", today)
        self.assertIn("TR-1043S2D", today)


if __name__ == "__main__":
    unittest.main()
