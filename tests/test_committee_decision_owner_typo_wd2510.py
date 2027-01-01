"""Committee decision owner typo (wd2510).

Hand calculation first (today 2027-01-11): meeting SC-2510 on
2027-01-05, cadence 30 days entered, next due 2027-02-04.
Decision A "Refit guard2510" due 2027-01-09, owner written
"Danna2510", the minutes say Dana2510: overdue by 2 days.
Decision B "Order gloves2510" due 2027-01-20, owner Omar2510:
not overdue. Decisions 2, overdue 1. Correcting A's owner with
a written reason leaves both due dates and the counts standing,
names old and new with the reason on the meeting page, and puts
Dana2510 in the CSV. Blank, same owner, and no reason are
refused by name and nothing is stored.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeDecisionOwnerTypo2510Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2510",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-2510",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Layla2510",
                "cadence_days": "30",
                "notes": "January committee2510",
            },
        )
        self.pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])
        for text, owner, due in (
            ("Refit guard2510", "Danna2510", "2027-01-09"),
            ("Order gloves2510", "Omar2510", "2027-01-20"),
        ):
            self.post_ok(
                f"/committee/{self.pk}",
                {"form": "decision", "decision": text, "owner": owner, "due_date": due},
            )
        self.decision_id = int(
            self.sql(
                "SELECT id FROM committee_decisions WHERE decision=?",
                ("Refit guard2510",),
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

    def correct(self, owner: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_owner",
                "decision_id": str(self.decision_id),
                "owner": owner,
                "reason": reason,
            },
        )
        return str(status), str(body)

    def test_owner_typo_corrected_counts_stand(self) -> None:
        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 1", page)
        self.assertIn("Danna2510", page)

        for owner, reason in (
            ("", "minutes2510"),
            ("Danna2510", "minutes2510"),
            ("Dana2510", ""),
        ):
            status, body = self.correct(owner, reason)
            self.assertFalse(status.startswith("303"), (owner, status, body[-400:]))
            self.assertEqual(
                self.sql(
                    "SELECT owner FROM committee_decisions WHERE id=?",
                    (self.decision_id,),
                ),
                [("Danna2510",)],
            )

        status, body = self.correct("Dana2510", "minutes say Dana2510")
        self.assertTrue(status.startswith("303"), (status, body[-600:]))

        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 1", page)
        self.assertIn("Dana2510", page)
        self.assertIn("Danna2510", page)  # old name kept named
        self.assertIn("minutes say Dana2510", page)
        self.assertIn("2027-01-09", page)
        self.assertIn("2027-01-20", page)
        self.assertIn("next meeting due 2027-02-04", page)
        csv_body = self.get_ok(f"/committee/{self.pk}.csv")
        self.assertIn("Dana2510", csv_body)
        # wd2547: the old owner is now named in the CSV correction_note
        # history column, with its reason; the owner column stands.
        self.assertIn("Danna2510 -> Dana2510", csv_body)


if __name__ == "__main__":
    unittest.main()
