"""Committee decision due date typo (main1646-site-3).

Hand calculation first (today 2027-01-11): meeting SC-1646S3 on
2027-01-05, cadence 30 days entered, next due 2027-02-04.
Decision A "Refit guard1646S3" owner Dana1646S3 due typed
2027-01-09, the minutes say 2027-01-20: overdue by 2 days,
wrongly. Decision B "Order gloves1646S3" owner Omar1646S3 due
2027-01-20: not overdue. Decisions 2, overdue 1. Blank, same,
no-reason, before-meeting and invalid due dates are refused and
nothing is stored. Correcting A to 2027-01-20 leaves decisions 2
and overdue 0, names old -> new with the reason on the meeting
page and in the CSV correction note. Correcting A onto an
identical decision's due date is refused. After conversion the
correction carries to the linked action while it still stands
with the old due date, never to an action deliberately due
another day, and never into an identical open action.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeDecisionDueMain1646S3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1646S3",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-1646S3",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Layla1646S3",
                "cadence_days": "30",
                "notes": "January committee1646S3",
            },
        )
        self.pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])
        self.a = self.add_decision("Refit guard1646S3", "Dana1646S3", "2027-01-09")
        self.b = self.add_decision("Order gloves1646S3", "Omar1646S3", "2027-01-20")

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def add_decision(self, text: str, owner: str, due: str) -> int:
        self.post_ok(
            f"/committee/{self.pk}",
            {"form": "decision", "decision": text, "owner": owner, "due_date": due},
        )
        return int(
            self.sql(
                "SELECT MAX(id) FROM committee_decisions WHERE decision=?", (text,)
            )[0][0]
        )

    def correct_due(self, decision_id: int, due: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_due",
                "decision_id": str(decision_id),
                "due_date": due,
                "reason": reason,
            },
        )
        return str(status), str(body)

    def due_of(self, decision_id: int) -> str:
        return str(
            self.sql(
                "SELECT due_date FROM committee_decisions WHERE id=?", (decision_id,)
            )[0][0]
        )

    def action_due_of(self, decision_id: int) -> str:
        return str(
            self.sql(
                "SELECT a.due_date FROM committee_decisions d "
                "JOIN actions a ON a.id=d.action_id WHERE d.id=?",
                (decision_id,),
            )[0][0]
        )

    def convert(self, decision_id: int, title: str, owner: str, due: str) -> None:
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(decision_id),
                "title": title,
                "owner": owner,
                "due_date": due,
            },
        )

    def test_due_typo_corrected_and_carried(self) -> None:
        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 1", page)
        self.assertIn("next meeting due 2027-02-04", page)

        for due, reason in (
            ("", "minutes1646S3"),
            ("2027-01-09", "minutes1646S3"),
            ("2027-01-20", ""),
            ("2027-01-04", "minutes1646S3"),
            ("2027-02-30", "minutes1646S3"),
        ):
            status, body = self.correct_due(self.a, due, reason)
            self.assertFalse(status.startswith("303"), (due, status, body[-400:]))
            self.assertEqual(self.due_of(self.a), "2027-01-09")

        status, body = self.correct_due(self.a, "2027-01-20", "minutes say 2027-01-20")
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(self.due_of(self.a), "2027-01-20")

        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 0", page)
        self.assertIn("2027-01-09 -&gt; 2027-01-20", page)
        self.assertIn("minutes say 2027-01-20", page)
        csv_body = self.get_ok(f"/committee/{self.pk}.csv")
        self.assertIn("2027-01-09 -> 2027-01-20", csv_body)

        self.add_decision("Refit guard1646S3", "Dana1646S3", "2027-01-27")
        status, body = self.correct_due(self.a, "2027-01-27", "minutes1646S3")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.due_of(self.a), "2027-01-20")

        self.convert(self.a, "Refit guard1646S3", "Dana1646S3", "2027-01-20")
        status, body = self.correct_due(self.a, "2027-01-21", "supplier1646S3")
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(self.due_of(self.a), "2027-01-21")
        self.assertEqual(self.action_due_of(self.a), "2027-01-21")

        self.convert(self.b, "Order gloves1646S3", "Omar1646S3", "2027-01-22")
        status, body = self.correct_due(self.b, "2027-01-27", "minutes1646S3")
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(self.due_of(self.b), "2027-01-27")
        self.assertEqual(self.action_due_of(self.b), "2027-01-22")

        d = self.add_decision("Refit guard1646S3", "Dana1646S3", "2027-01-28")
        self.convert(d, "Refit guard1646S3", "Dana1646S3", "2027-01-28")
        status, body = self.correct_due(self.a, "2027-01-28", "minutes1646S3")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.due_of(self.a), "2027-01-21")
        self.assertEqual(self.action_due_of(self.a), "2027-01-21")


if __name__ == "__main__":
    unittest.main()
