"""Actions list view: a typed view that is not open/overdue/all is
refused by name, never silently shown as the open list."""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionsViewTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        # Hand calc, today 2028-06-15: due 06-10 is overdue, 06-20 open.
        for title, due in (
            ("Fix guardrail2490", "2028-06-10"),
            ("Paint gate2490", "2028-06-20"),
        ):
            status, _h, body = self.c.post(
                "/actions/new",
                {
                    "title": title,
                    "site_id": "1",
                    "owner": "Nadia2490",
                    "due_date": due,
                },
            )
            self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_unknown_view_refused_by_name_showing_nothing(self) -> None:
        for typed in ("closed", "overdu", "OPEN"):
            status, _h, body = self.c.request("GET", f"/actions?view={typed}")
            self.assertTrue(status.startswith("400"), (typed, status, body))
            self.assertIn(typed, body)
            self.assertNotIn("Fix guardrail2490", body)
            self.assertNotIn("Paint gate2490", body)

    def test_known_views_and_absent_unchanged(self) -> None:
        status, _h, body = self.c.request("GET", "/actions?view=overdue")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Fix guardrail2490", body)
        self.assertNotIn("Paint gate2490", body)
        for path in ("/actions?view=all", "/actions?view=open", "/actions"):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("200"), (path, status))
            self.assertIn("Fix guardrail2490", body)
            self.assertIn("Paint gate2490", body)


if __name__ == "__main__":
    unittest.main()
