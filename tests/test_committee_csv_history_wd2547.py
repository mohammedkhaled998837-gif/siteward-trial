"""Committee correction history in CSV (wd2547).

Hand calculation first (today 2027-01-11): meeting SC-2547 on
2027-01-05, cadence 30 days entered, next due 2027-02-04. Chair
written "Danna2547", the minutes say "Dana2547". Decision A text
written "Refit guadr2547" -> "Refit guard2547", owner written
"Omarr2547" -> "Omar2547", due 2027-01-09: overdue by 2 days.
Decision B due 2027-01-20: not overdue. Decisions 2, overdue 1.
Correcting chair, text and owner, each with a written reason,
leaves dates and counts standing, and the CSV names every
old -> new with its reason, so corrected values do not read as
first recorded. A correction with no reason is refused and
nothing is stored.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeCsvHistory2547Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2547",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-2547",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Danna2547",
                "cadence_days": "30",
                "notes": "January committee2547",
            },
        )
        self.pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])
        for text, owner, due in (
            ("Refit guadr2547", "Omarr2547", "2027-01-09"),
            ("Order gloves2547", "Sara2547", "2027-01-20"),
        ):
            self.post_ok(
                f"/committee/{self.pk}",
                {"form": "decision", "decision": text, "owner": owner, "due_date": due},
            )
        self.decision_id = int(
            self.sql(
                "SELECT id FROM committee_decisions WHERE decision=?",
                ("Refit guadr2547",),
            )[0][0]
        )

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

    def test_corrections_named_in_csv_counts_stand(self) -> None:
        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 1", page)

        # No reason: refused, nothing stored.
        status, _h, _body = self.c.post(
            f"/committee/{self.pk}",
            {"form": "correct_chair", "chair": "Dana2547", "reason": ""},
        )
        self.assertFalse(status.startswith("303"))
        self.assertEqual(
            self.sql("SELECT chair FROM committee_meetings WHERE id=?", (self.pk,)),
            [("Danna2547",)],
        )

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_chair",
                "chair": "Dana2547",
                "reason": "minutes say Dana2547",
            },
        )
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_text",
                "decision_id": str(self.decision_id),
                "decision": "Refit guard2547",
                "reason": "minutes say guard2547",
            },
        )
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_owner",
                "decision_id": str(self.decision_id),
                "owner": "Omar2547",
                "reason": "minutes say Omar2547",
            },
        )

        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 1", page)
        self.assertIn("next meeting due 2027-02-04", page)

        rows = list(
            csv.DictReader(io.StringIO(self.get_ok(f"/committee/{self.pk}.csv")))
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["chair"], "Dana2547")
        self.assertEqual(rows[0]["decision"], "Refit guard2547")
        self.assertEqual(rows[0]["decision_owner"], "Omar2547")
        self.assertEqual(rows[0]["decision_due"], "2027-01-09")
        self.assertEqual(rows[0]["overdue"], "overdue")
        self.assertEqual(rows[1]["decision_due"], "2027-01-20")
        self.assertEqual(rows[1]["overdue"], "")
        note = rows[0]["correction_note"]
        self.assertIn("Danna2547 -> Dana2547", note)
        self.assertIn("minutes say Dana2547", note)
        self.assertIn("Refit guadr2547 -> Refit guard2547", note)
        self.assertIn("minutes say guard2547", note)
        self.assertIn("Omarr2547 -> Omar2547", note)
        self.assertIn("minutes say Omar2547", note)
        self.assertEqual(rows[1]["correction_note"], note)


if __name__ == "__main__":
    unittest.main()
