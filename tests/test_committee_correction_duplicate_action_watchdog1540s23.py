"""A committee decision correction carried to its converted open
action must not make that action identical to another open action.

Hand calculation first (today pinned 2027-01-11): site
Alpha1540S23 opened 2026-12-01; meeting SC-1540S23 on 2027-01-06;
every decision and action below is due 2027-01-20, so none is
overdue and the open count is the number converted.

- Decisions "Refit guard north1540S23" (Mona1540S23) and "Refit
  guard south1540S23" (Omar1540S23) both convert to an action
  titled "Refit guard1540S23" owned by their decision owner:
  2 open actions, owners Mona1540S23 x1 and Omar1540S23 x1, no
  identical pair. Correcting the north decision's owner to
  Omar1540S23 would carry to its action and leave two identical
  open actions (same title, site, owner, due date), so it is
  refused naming the south action; the decision stays
  Mona1540S23 and the owners stay 1 and 1. Correcting it to
  Petra1540S23 instead stands: owners Petra1540S23 x1 and
  Omar1540S23 x1.
- Decisions "Order gloves1540S23" (Sara1540S23) and "Paint
  lines1540S23" (Tara1540S23) convert to actions titled as the
  decisions, both deliberately owned by Quinn1540S23: 4 open
  actions in all. Correcting the gloves decision's text to
  "Paint lines1540S23" would carry to its action title and
  duplicate the paint action, so it is refused naming that
  action and the text stays "Order gloves1540S23". Correcting
  it to "Order boots1540S23" stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeCorrectionDuplicate1540S23Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1540S23",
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
                "meeting_id": "SC-1540S23",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Dina1540S23",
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

    def convert(self, decision_id: int, title: str, owner: str) -> int:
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
        return int(
            self.sql(
                "SELECT action_id FROM committee_decisions WHERE id=?",
                (decision_id,),
            )[0][0]
        )

    def test_correction_carried_to_action_refuses_identical_open_action(self) -> None:
        north = self.decision("Refit guard north1540S23", "Mona1540S23")
        north_action = self.convert(north, "Refit guard1540S23", "Mona1540S23")
        south = self.decision("Refit guard south1540S23", "Omar1540S23")
        south_action = self.convert(south, "Refit guard1540S23", "Omar1540S23")
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(2,)]
        )

        body = self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_owner",
                "decision_id": str(north),
                "owner": "Omar1540S23",
                "reason": "minutes name the real owner",
            },
        )
        self.assertIn(
            f"identical open action already exists (action #{south_action}", body
        )
        self.assertEqual(
            self.sql("SELECT owner FROM committee_decisions WHERE id=?", (north,)),
            [("Mona1540S23",)],
        )
        self.assertEqual(
            self.sql("SELECT owner FROM actions WHERE id=?", (north_action,)),
            [("Mona1540S23",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT owner, COUNT(*) FROM actions WHERE status='open' "
                "GROUP BY owner ORDER BY owner"
            ),
            [("Mona1540S23", 1), ("Omar1540S23", 1)],
        )

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_owner",
                "decision_id": str(north),
                "owner": "Petra1540S23",
                "reason": "minutes name the real owner",
            },
        )
        self.assertEqual(
            self.sql("SELECT owner FROM actions WHERE id=?", (north_action,)),
            [("Petra1540S23",)],
        )

        gloves = self.decision("Order gloves1540S23", "Sara1540S23")
        gloves_action = self.convert(gloves, "Order gloves1540S23", "Quinn1540S23")
        paint = self.decision("Paint lines1540S23", "Tara1540S23")
        paint_action = self.convert(paint, "Paint lines1540S23", "Quinn1540S23")
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(4,)]
        )

        body = self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_text",
                "decision_id": str(gloves),
                "decision": "Paint lines1540S23",
                "reason": "minutes name the real work",
            },
        )
        self.assertIn(
            f"identical open action already exists (action #{paint_action}", body
        )
        self.assertEqual(
            self.sql("SELECT decision FROM committee_decisions WHERE id=?", (gloves,)),
            [("Order gloves1540S23",)],
        )
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=?", (gloves_action,)),
            [("Order gloves1540S23",)],
        )

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_text",
                "decision_id": str(gloves),
                "decision": "Order boots1540S23",
                "reason": "minutes name the real work",
            },
        )
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=?", (gloves_action,)),
            [("Order boots1540S23",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE due_date<'2027-01-11'"),
            [(0,)],
        )
