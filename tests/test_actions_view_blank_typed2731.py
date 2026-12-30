"""Actions list view read as typed: a present blank view is refused
naming the blank view, and a control character in the typed view is
refused naming the field and its code; no actions are shown."""

import os
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionsViewBlankTypedTests(unittest.TestCase):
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
        # Hand calc, today 2028-06-15: due 06-10 overdue, 06-20 open;
        # both are open actions, so open/all/absent show both titles
        # and overdue shows only the first.
        for title, due in (
            ("Fix guardrail2731", "2028-06-10"),
            ("Paint gate2731", "2028-06-20"),
        ):
            status, _h, body = self.c.post(
                "/actions/new",
                {
                    "title": title,
                    "site_id": "1",
                    "owner": "Nadia2731",
                    "due_date": due,
                },
            )
            self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_blank_and_control_view_refused_by_name(self) -> None:
        for typed, named in (
            ("", "blank"),
            (" ", "blank"),
            ("\t", "blank"),
            ("\x0bopen", "U+000B"),
            ("all\x85", "U+0085"),
            ("\x1b", "U+001B"),
        ):
            status, _h, body = self.c.request("GET", f"/actions?view={quote(typed)}")
            self.assertTrue(status.startswith("400"), (typed, status, body))
            self.assertIn(named, body, typed)
            self.assertNotIn("Fix guardrail2731", body)
            self.assertNotIn("Paint gate2731", body)

    def test_absent_and_named_views_unchanged(self) -> None:
        status, _h, body = self.c.request("GET", "/actions?view=overdue")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Fix guardrail2731", body)
        self.assertNotIn("Paint gate2731", body)
        for path in ("/actions?view=all", "/actions?view=open", "/actions"):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("200"), (path, status))
            self.assertIn("Fix guardrail2731", body)
            self.assertIn("Paint gate2731", body)


if __name__ == "__main__":
    unittest.main()
