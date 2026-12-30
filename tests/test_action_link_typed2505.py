"""New-action link: a typed observation/case id that is not an
existing record is refused by name on the GET, never silently
shown as a blank unlinked form; Arabic-Indic digits read
canonically."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionLinkTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co2505",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard2505",
                "street_address": "1 Yard Rd",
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
        # Hand calc: one inspection, one observation -> observation 1.
        status, headers, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2028-06-10",
                "inspector": "Sara2505",
                "area": "Slab2505",
                "status": "done",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        insp = int(headers["Location"].rsplit("/", 1)[1])
        self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2028-06-10",
                "observer": "Sara2505",
                "location": "Bay2505",
                "severity": "high",
                "description": "Rail missing2505",
            },
        )
        conn = sqlite3.connect(self.db)
        self.obs_id = conn.execute("SELECT MAX(id) FROM observations").fetchone()[0]
        conn.close()
        self.assertEqual(self.obs_id, 1)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_ghost_or_malformed_link_refused_by_name_no_form(self) -> None:
        for path, typed in (
            ("/actions/new?observation_id=99999", "99999"),
            ("/actions/new?incident_id=abc", "abc"),
            ("/actions/new?observation_id=1_0", "1_0"),
        ):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("400"), (path, status, body))
            self.assertIn(typed, body)
            self.assertNotIn("Assign action", body)
        # Both bad: both named.
        status, _h, body = self.c.request(
            "GET", "/actions/new?observation_id=99999&incident_id=88888"
        )
        self.assertTrue(status.startswith("400"), (status, body))
        self.assertIn("99999", body)
        self.assertIn("88888", body)
        self.assertNotIn("Assign action", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])

    def test_arabic_link_read_canonically_and_posts_linked(self) -> None:
        status, _h, body = self.c.request("GET", "/actions/new?observation_id=١")
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("Rail missing2505", body)
        self.assertIn("value='1'", body)
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix rail2505",
                "site_id": "1",
                "owner": "Nadia2505",
                "due_date": "2028-06-20",
                "observation_id": "١",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sql("SELECT observation_id FROM actions"), [(1,)])

    def test_absent_and_plain_link_unchanged(self) -> None:
        for path in ("/actions/new", "/actions/new?observation_id=1"):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("200"), (path, status))
            self.assertIn("Assign action", body)
        _s, _h, body = self.c.request("GET", "/actions/new?observation_id=1")
        self.assertIn("Rail missing2505", body)


if __name__ == "__main__":
    unittest.main()
