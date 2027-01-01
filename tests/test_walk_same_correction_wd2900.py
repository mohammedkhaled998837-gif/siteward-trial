"""Safety walk correction resubmitted with recorded values refused.

Worked figures first (today 2027-01-11): walk SW-2900 on
2027-01-08 by Managerr2900, area Levels 1-2. F-2900-A due
2027-01-09 open, overdue 2 days; F-2900-B due 2027-01-15 open.
Open 2 / 2, closed share 0.00%. Correcting walked_by to
Manager2900 and the finding owner Foremna2900 to Foreman2900,
each with a written reason, writes one history line each.
Resubmitting either form with the now-recorded values is
refused by name and writes no second history line; counts,
due dates and the overdue count stand.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkSameCorrectionWd2900Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site2900",
                "street_address": "1 Walk Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-2900",
                "site_id": "1",
                "walk_date": "2027-01-08",
                "walked_by": "Managerr2900",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        self.walk_pk = self.sql("SELECT id FROM safety_walks")[0][0]
        for fid, loc, desc, due in (
            ("F-2900-A", "Stairwell2900", "Guardrail gap2900", "2027-01-09"),
            ("F-2900-B", "Exit route2900", "Blocked exit2900", "2027-01-15"),
        ):
            self.post_ok(
                f"/safety-walk/{self.walk_pk}",
                {
                    "form": "add_finding",
                    "finding_id": fid,
                    "location": loc,
                    "description": desc,
                    "priority": "fix this week2900",
                    "owner": "Foremna2900",
                    "action_agreed": "Refit rail2900",
                    "due_date": due,
                },
            )
        self.finding_pk = self.sql(
            "SELECT id FROM safety_findings WHERE finding_id='F-2900-A'"
        )[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def walk_correct(self) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/safety-walk/{self.walk_pk}",
            {
                "form": "correct",
                "walk_date": "2027-01-08",
                "walked_by": "Manager2900",
                "area": "Levels 1-2",
                "notes": "",
                "reason": "walker name misspelled on the walk sheet",
                "actor": "Manager2900",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def finding_correct(self) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/safety-walk/{self.walk_pk}/finding/{self.finding_pk}",
            {
                "form": "correct",
                "location": "Stairwell2900",
                "description": "Guardrail gap2900",
                "priority": "fix this week2900",
                "owner": "Foreman2900",
                "action_agreed": "Refit rail2900",
                "due_date": "2027-01-09",
                "reason": "owner name misspelled on the walk sheet",
                "actor": "Manager2900",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_same_correction_refused_history_stands(self) -> None:
        status, _body = self.walk_correct()
        self.assertTrue(status.startswith("303"), status)
        status, _body = self.finding_correct()
        self.assertTrue(status.startswith("303"), status)
        walk_note = self.sql("SELECT correction_note FROM safety_walks")[0][0]
        finding_note = self.sql(
            "SELECT correction_note FROM safety_findings WHERE finding_id='F-2900-A'"
        )[0][0]
        self.assertIn("Managerr2900 -> Manager2900", walk_note)
        self.assertIn("Foremna2900 -> Foreman2900", finding_note)

        _status, body = self.walk_correct()
        self.assertIn("already stands", body)
        _status, body = self.finding_correct()
        self.assertIn("already stands", body)
        self.assertEqual(
            self.sql("SELECT correction_note FROM safety_walks"), [(walk_note,)]
        )
        self.assertEqual(
            self.sql(
                "SELECT correction_note FROM safety_findings "
                "WHERE finding_id='F-2900-A'"
            ),
            [(finding_note,)],
        )
        page = self.get_ok(f"/safety-walk/{self.walk_pk}")
        self.assertIn("2 open / 2 findings", page)
        self.assertIn("closed share: 0.00%", page)


if __name__ == "__main__":
    unittest.main()
