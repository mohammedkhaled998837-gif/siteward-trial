"""Year board counts only sites that owe a separate 300A summary.

Hand expectation first (closing 2026 on 2027-02-10): Main Reader1
certified its 2026 summary; Missing Reader1 operated in 2026 and
owes one; Shared Reader1 was short-term in 2026 with its records
kept on Main Reader1's log, so it owes no separate summary and
its 300A screen refuses one; Future Reader1 opens 2027-03-01;
Old Reader1 closed 2025-12-31. Sites 5, summaries present 1,
certified 1, draft 0, missing 1, no separate summary 3, and the
certified share is 1 of the 2 sites that owe one = 50.00%.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class YearBoardSummaryOwedReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok(
            "/sites",
            dict(SITE, name="Main Reader1", opened_date="2026-01-05"),
        )
        self.post_ok(
            "/sites",
            dict(SITE, name="Missing Reader1", opened_date="2026-02-01"),
        )
        self.post_ok(
            "/sites",
            dict(
                SITE,
                name="Shared Reader1",
                opened_date="2026-06-01",
                expected_duration="short_term",
                log_arrangement="shared_log",
                shared_log_with="Main Reader1",
                is_establishment="0",
            ),
        )
        self.post_ok(
            "/sites",
            dict(SITE, name="Future Reader1", opened_date="2027-03-01"),
        )
        self.post_ok(
            "/sites",
            dict(SITE, name="Old Reader1", opened_date="2025-01-05"),
        )
        self.post_ok(
            "/sites/5/close",
            {"closed_date": "2025-12-31", "closure_reason": "finished"},
        )
        self.post_ok(
            "/forms/300a?site=1&year=2026",
            {
                "annual_average_employees": "10",
                "total_hours_worked": "20000",
                "certified_by": "Dana Executive",
                "certified_title": "President",
                "certified_phone": "512-555-0100",
                "certified_date": "2027-01-15",
                "change_reason": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def test_only_sites_that_owe_a_summary_count_missing(self) -> None:
        status, _h, body = self.c.request("GET", "/year-board?year=2026")
        self.assertTrue(status.startswith("200"), status)
        for text in (
            "sites: 5",
            "summaries present: 1",
            "certified: 1",
            "draft: 0",
            "missing: 1",
            "no separate summary: 3",
            "certified share: 50.00%",
            "shared log with Main Reader1",
            "not operating in 2026",
        ):
            self.assertIn(text, body)

        status, _h, raw = self.c.request("GET", "/year-board.csv?year=2026")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(raw))))
        states = {row[1]: row[2] for row in rows[1:]}
        self.assertEqual(
            states,
            {
                "Future Reader1": "not operating in year",
                "Main Reader1": "certified",
                "Missing Reader1": "missing",
                "Old Reader1": "not operating in year",
                "Shared Reader1": "shared log",
            },
        )


if __name__ == "__main__":
    unittest.main()
