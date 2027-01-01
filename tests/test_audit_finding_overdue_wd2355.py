"""Audit finding due date corrected earlier into overdue.

Hand expectation, written before running. Today 2027-01-11.
Action due 2027-01-20 is not overdue. Correcting its due date
earlier to 2027-01-09 makes it overdue by 2 days: Today must
name it with owner and due date until it is closed with
evidence and a verifier. A second action due 2027-01-25 stays
off the overdue card throughout.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AuditFindingOverdueWd2355Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha",
                "opened_date": "2026-11-02",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, title, due):
        self.post_ok(
            "/actions/new",
            {
                "title": title,
                "description": "",
                "site_id": "1",
                "owner": "Mona",
                "due_date": due,
            },
        )

    def today(self):
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_corrected_earlier_named_until_closed(self):
        self.add("Audit finding: guardrail gap wd2355", "2027-01-20")
        self.add("Audit finding: signage wd2355", "2027-01-25")
        self.assertNotIn("guardrail gap wd2355", self.today())

        self.post_ok(
            "/actions/1/edit",
            {
                "title": "Audit finding: guardrail gap wd2355",
                "description": "",
                "site_id": "1",
                "owner": "Mona",
                "due_date": "2027-01-09",
            },
        )
        body = self.today()
        self.assertIn("Overdue corrective actions", body)
        self.assertIn("guardrail gap wd2355", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("Mona", body)
        self.assertNotIn("signage wd2355", body)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("guardrail gap wd2355", self.today())

        self.post_ok(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Rail refitted and photographed",
                "verified_by": "Omar",
            },
        )
        body = self.today()
        self.assertNotIn("guardrail gap wd2355", body)
        self.assertNotIn("signage wd2355", body)


if __name__ == "__main__":
    unittest.main()
