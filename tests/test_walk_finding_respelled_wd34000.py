"""Respelled live walk finding refused, counts stand (wd34000).

Hand calculation first (today 2027-01-11): walk SW-34000 on
2027-01-08 by Mona34000, area Levels34000. Finding F-34000A at
"Stairwell 34000", "Guardrail gap34000", owner Omar34000, due
2027-01-20: live findings 1, open 1. The same finding again as
F-34000B typed "stairwell  34000" / "guardrail  gap34000" must be
refused naming F-34000A, live staying 1. A different finding at the
same location, "Loose tread34000", is accepted: live 2. Withdraw
F-34000A ("entered twice34000"): live 1; re-recording the respelled
finding as F-34000C then stands because a withdrawn finding does
not block: live 2, withdrawn 1. Restoring F-34000A after that must
be refused naming F-34000C, live staying 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkFindingRespelledWd34000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site34000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-34000",
                "site_id": "1",
                "walk_date": "2027-01-08",
                "walked_by": "Mona34000",
                "area": "Levels34000",
                "notes": "",
            },
        )
        self.walk_pk = self.sql("SELECT id FROM safety_walks WHERE walk_id='SW-34000'")[
            0
        ][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def counts(self) -> tuple[int, int]:
        live = self.sql("SELECT COUNT(*) FROM safety_findings WHERE withdrawn=0")[0][0]
        withdrawn = self.sql("SELECT COUNT(*) FROM safety_findings WHERE withdrawn=1")[
            0
        ][0]
        return int(live), int(withdrawn)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def add(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "add_finding",
            "finding_id": "F-34000A",
            "location": "Stairwell 34000",
            "description": "Guardrail gap34000",
            "priority": "fix this week34000",
            "owner": "Omar34000",
            "action_agreed": "Refit rail34000",
            "due_date": "2027-01-20",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/safety-walk/{self.walk_pk}", fields)
        return str(status), str(body)

    def test_respelled_live_finding_refused_counts_stand(self) -> None:
        status, _body = self.add()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 0))

        status, body = self.add(
            finding_id="F-34000B",
            location="stairwell  34000",
            description="guardrail  gap34000",
        )
        self.assertIn("F-34000A", body)
        self.assertIn("already on this walk", body)
        self.assertEqual(self.counts(), (1, 0))

        status, _body = self.add(finding_id="F-34000D", description="Loose tread34000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 0))

        finding_pk = self.sql(
            "SELECT id FROM safety_findings WHERE finding_id='F-34000A'"
        )[0][0]
        action = f"/safety-walk/{self.walk_pk}/finding/{finding_pk}"
        self.post_ok(
            action,
            {
                "form": "withdraw",
                "reason": "entered twice34000",
                "actor": "Mona34000",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.counts(), (1, 1))

        status, _body = self.add(
            finding_id="F-34000C",
            location="stairwell  34000",
            description="guardrail  gap34000",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))

        _status, _h, body = self.c.post(
            action,
            {
                "form": "restore",
                "reason": "rail still missing34000",
                "actor": "Omar34000",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("F-34000C", body)
        self.assertIn("already on this walk", body)
        self.assertEqual(self.counts(), (2, 1))


if __name__ == "__main__":
    unittest.main()
