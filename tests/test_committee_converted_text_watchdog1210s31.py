"""Correcting a converted committee decision's text carries to
the linked action still standing with the old text.

Hand calculation first (today pinned 2027-01-11): site
Alpha1210S31 opened 2026-12-01; meeting SC-1210S31 on
2027-01-06, cadence 30 days, next due 2027-02-05. All decisions
due 2027-01-20, so overdue decisions 0.
- Decision A "Refit south guard1210S31" owner Dana1210S31,
  converted with the same title. Correcting the text to
  "Refit north guard1210S31" moves the action title and its
  conversion description too; owner and due date stand.
- Decision B "Order glove1210S31" owner Omar1210S31, converted
  under the deliberate title "Buy PPE1210S31". Correcting to
  "Order gloves1210S31" leaves that title standing and carries
  only the still-exact conversion description.
- Decision C unconverted; correcting it stands and actions
  stay exactly 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeConvertedText1210S31Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S31",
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
                "meeting_id": "SC-1210S31",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Dina1210S31",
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

    def correct_text(self, decision_id: int, text: str) -> None:
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_text",
                "decision_id": str(decision_id),
                "decision": text,
                "reason": "minutes name the real work",
            },
        )

    def test_corrected_text_carries_to_linked_action(self) -> None:
        a = self.decision("Refit south guard1210S31", "Dana1210S31")
        self.convert(a, "Refit south guard1210S31", "Dana1210S31")
        b = self.decision("Order glove1210S31", "Omar1210S31")
        self.convert(b, "Buy PPE1210S31", "Omar1210S31")
        c = self.decision("Paint lines1210S31", "Sara1210S31")

        self.correct_text(a, "Refit north guard1210S31")
        self.assertEqual(
            self.sql("SELECT decision FROM committee_decisions WHERE id=?", (a,)),
            [("Refit north guard1210S31",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT title, description, owner, due_date FROM actions "
                "WHERE committee_decision_id=?",
                (a,),
            ),
            [
                (
                    "Refit north guard1210S31",
                    (
                        "From safety committee SC-1210S31 (2027-01-06): "
                        "Refit north guard1210S31"
                    ),
                    "Dana1210S31",
                    "2027-01-20",
                )
            ],
        )

        self.correct_text(b, "Order gloves1210S31")
        self.assertEqual(
            self.sql(
                "SELECT title, description FROM actions WHERE committee_decision_id=?",
                (b,),
            ),
            [
                (
                    "Buy PPE1210S31",
                    (
                        "From safety committee SC-1210S31 (2027-01-06): "
                        "Order gloves1210S31"
                    ),
                )
            ],
        )

        self.correct_text(c, "Paint walkways1210S31")
        self.assertEqual(
            self.sql("SELECT decision FROM committee_decisions ORDER BY id"),
            [
                ("Refit north guard1210S31",),
                ("Order gloves1210S31",),
                ("Paint walkways1210S31",),
            ],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(2,)])


if __name__ == "__main__":
    unittest.main()
