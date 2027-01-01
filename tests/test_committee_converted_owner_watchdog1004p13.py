"""Correcting a converted committee decision's owner carries to
the linked action when the action still stands with the old owner.

Hand calculation first (today pinned 2027-01-11): site
Alpha1004P13 opened 2026-12-01; meeting SC-1004P13 on 2027-01-06,
cadence 30 days, next due 2027-02-05.
- Decision A owner Mona1004P13 due 2027-01-20, converted to an
  action owned by Mona1004P13. Correcting the decision owner to
  Omar1004P13 moves the action too: actions owned by Mona1004P13
  = 0, by Omar1004P13 = 1.
- Decision B owner Petra1004P13 due 2027-01-20, converted to an
  action deliberately owned by Quinn1004P13. Correcting the
  decision owner to Ruth1004P13 leaves the action with Quinn1004P13.
- Decision C owner Sara1004P13, unconverted; correcting to
  Tara1004P13 stands and actions stay exactly 2, none overdue.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeConvertedOwner1004P13Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1004P13",
                "street_address": "9 Dock Rd",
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
            "/committee",
            {
                "meeting_id": "SC-1004P13",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Dina1004P13",
                "cadence_days": "30",
                "notes": "January committee",
            },
        )
        self.pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def decision(self, text: str, owner: str) -> int:
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": text,
                "owner": owner,
                "due_date": "2027-01-20",
            },
        )
        return int(
            self.sql("SELECT id FROM committee_decisions WHERE decision=?", (text,))[0][
                0
            ]
        )

    def convert(self, decision_id: int, title: str, owner: str) -> None:
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(decision_id),
                "title": title,
                "owner": owner,
                "due_date": "2027-01-20",
            },
        )

    def correct_owner(self, decision_id: int, owner: str) -> None:
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_owner",
                "decision_id": str(decision_id),
                "owner": owner,
                "reason": "minutes name the real owner",
            },
        )

    def test_corrected_owner_carries_to_linked_action(self) -> None:
        a = self.decision("Refit guard1004P13", "Mona1004P13")
        self.convert(a, "Refit guard1004P13", "Mona1004P13")
        b = self.decision("Order gloves1004P13", "Petra1004P13")
        self.convert(b, "Order gloves1004P13", "Quinn1004P13")
        c = self.decision("Paint lines1004P13", "Sara1004P13")

        self.correct_owner(a, "Omar1004P13")
        self.assertEqual(
            self.sql("SELECT owner FROM committee_decisions WHERE id=?", (a,)),
            [("Omar1004P13",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT owner, due_date FROM actions WHERE committee_decision_id=?",
                (a,),
            ),
            [("Omar1004P13", "2027-01-20")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE owner='Mona1004P13'"),
            [(0,)],
        )

        self.correct_owner(b, "Ruth1004P13")
        self.assertEqual(
            self.sql("SELECT owner FROM committee_decisions WHERE id=?", (b,)),
            [("Ruth1004P13",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT owner FROM actions WHERE committee_decision_id=?",
                (b,),
            ),
            [("Quinn1004P13",)],
        )

        self.correct_owner(c, "Tara1004P13")
        self.assertEqual(
            self.sql("SELECT owner FROM committee_decisions ORDER BY id"),
            [("Omar1004P13",), ("Ruth1004P13",), ("Tara1004P13",)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(2,)])
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE due_date<'2027-01-11'"),
            [(0,)],
        )
