"""Committee decision text typo (wd2514).

Hand calculation first (today 2027-01-11): meeting SC-2514 on
2027-01-05, cadence 30 days entered, next due 2027-02-04.
Decision A written "Refit guadr2514", the minutes say
"Refit guard2514", owner Dana2514, due 2027-01-09: overdue by
2 days. Decision B "Order gloves2514" due 2027-01-20, owner
Omar2514: not overdue. Decisions 2, overdue 1. Correcting A's
text with a written reason leaves owners, both due dates and
the counts standing, names old and new with the reason on the
meeting page, and puts the corrected text in the CSV. Blank,
same text, and no reason are refused by name and nothing is
stored.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeDecisionTextTypo2514Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2514",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-2514",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Layla2514",
                "cadence_days": "30",
                "notes": "January committee2514",
            },
        )
        self.pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])
        for text, owner, due in (
            ("Refit guadr2514", "Dana2514", "2027-01-09"),
            ("Order gloves2514", "Omar2514", "2027-01-20"),
        ):
            self.post_ok(
                f"/committee/{self.pk}",
                {"form": "decision", "decision": text, "owner": owner, "due_date": due},
            )
        self.decision_id = int(
            self.sql(
                "SELECT id FROM committee_decisions WHERE decision=?",
                ("Refit guadr2514",),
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

    def correct(self, decision: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_text",
                "decision_id": str(self.decision_id),
                "decision": decision,
                "reason": reason,
            },
        )
        return str(status), str(body)

    def test_text_typo_corrected_counts_stand(self) -> None:
        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 1", page)
        self.assertIn("Refit guadr2514", page)

        for decision, reason in (
            ("", "minutes2514"),
            ("Refit guadr2514", "minutes2514"),
            ("Refit guard2514", ""),
        ):
            status, body = self.correct(decision, reason)
            self.assertFalse(status.startswith("303"), (decision, status, body[-400:]))
            self.assertEqual(
                self.sql(
                    "SELECT decision FROM committee_decisions WHERE id=?",
                    (self.decision_id,),
                ),
                [("Refit guadr2514",)],
            )

        status, body = self.correct("Refit guard2514", "minutes say guard2514")
        self.assertTrue(status.startswith("303"), (status, body[-600:]))

        page = self.get_ok(f"/committee/{self.pk}")
        self.assertIn("Decisions: 2 · overdue decisions: 1", page)
        self.assertIn("Refit guard2514", page)
        self.assertIn("Refit guadr2514", page)  # old text kept named
        self.assertIn("minutes say guard2514", page)
        self.assertIn("Dana2514", page)
        self.assertIn("2027-01-09", page)
        self.assertIn("2027-01-20", page)
        self.assertIn("next meeting due 2027-02-04", page)
        csv_body = self.get_ok(f"/committee/{self.pk}.csv")
        self.assertIn("Refit guard2514", csv_body)
        # wd2547: the old text is now named in the CSV correction_note
        # history column, with its reason; the decision column stands.
        self.assertIn("Refit guadr2514 -> Refit guard2514", csv_body)


if __name__ == "__main__":
    unittest.main()
