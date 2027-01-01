"""Scaffold reinspection after a same-day fix.

Hand calculation first (today 2027-01-11, interval 7 days):
SC-2344 erected 2027-01-05. Morning inspection 2027-01-11 by
Ana2344 fails, "guardrail missing2344" -> do not use. The
guardrail is fitted and Ana2344 reinspects the same day: pass,
"guardrail fitted2344" -> in service, next due 2027-01-18
(2027-01-11 + 7 days), both inspections standing (2). An exact
resubmit of the pass is the same inspection twice: refused by
name, still 2 standing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldReinspectSameDayWd2344Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Reinspect Site2344",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2344",
                "site_id": "1",
                "location": "North elevation2344",
                "description": "Tube and coupler2344",
                "erected_date": "2027-01-05",
                "competent_person": "Ana2344",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def inspect(self, result: str, findings: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/scaffolds/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Ana2344",
                "result": result,
                "findings": findings,
            },
        )
        return str(status), str(body)

    def standing(self) -> int:
        conn = sqlite3.connect(self.db)
        count = conn.execute(
            "SELECT COUNT(*) FROM scaffold_inspections WHERE withdrawn=0"
        ).fetchone()[0]
        conn.close()
        return int(count)

    def test_fail_fix_pass_same_day_same_person(self) -> None:
        status, _body = self.inspect("fail", "guardrail missing2344")
        self.assertTrue(status.startswith("303"), status)
        _s, _h, board = self.c.request("GET", "/scaffold-tags")
        self.assertIn("DO NOT USE", board)

        status, body = self.inspect("pass", "guardrail fitted2344")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.standing(), 2)
        _s, _h, board = self.c.request("GET", "/scaffold-tags")
        self.assertIn("IN SERVICE", board)
        self.assertIn("2027-01-18", board)
        self.assertIn("guardrail fitted2344", board)

        status, body = self.inspect("pass", "guardrail fitted2344")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Nothing was saved", body)
        self.assertIn("already", body)
        self.assertEqual(self.standing(), 2)


if __name__ == "__main__":
    unittest.main()
