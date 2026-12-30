"""Job hazard analysis per site/task: steps, hazards, controls,
review, sign-off, revision history, export.

Hand calculation first (week 2027-01-04..2027-01-10, today 2027-01-11):
- JHA-2880 "Deck pour" at Week Site2880, prepared 2027-01-04, review
  due 2027-04-10 as entered. Three steps: fall from edge (engineering),
  struck by pump hose (engineering), wet concrete skin contact (PPE).
- Reviewed 2027-01-06, signed 2027-01-07. Revised 2027-01-08 with a
  reason: revision 2, back to draft, revision-1 signed snapshot kept.
  Re-reviewed 2027-01-09, re-signed 2027-01-10.
- History events by hand: created + 3 steps + reviewed + signed +
  revised + reviewed + signed = 9. Steps stay 3 across the revision.
- Export: header + 3 step rows carrying revision 2 / signed / reviewer /
  signer / review due 2027-04-10.
- A second JHA left draft with review due 2027-01-09 is the only
  overdue review on 2027-01-11 (1 overdue; due 2027-04-10 is not).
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

CREATE = {
    "jha_id": "JHA-2880",
    "site_id": "1",
    "task": "Deck pour",
    "location": "Level 3 deck",
    "prepared_by": "Dina2880",
    "prepared_date": "2027-01-04",
    "review_due_date": "2027-04-10",
}
STEPS = [
    {
        "form": "add_step",
        "step": "Work at deck edge",
        "hazard": "Fall from edge",
        "control_kind": "engineering",
        "controls": "Guardrail on all open edges",
        "responsible": "Foreman2880",
    },
    {
        "form": "add_step",
        "step": "Pump concrete",
        "hazard": "Struck by pump hose",
        "control_kind": "engineering",
        "controls": "Hose whip checks and exclusion zone",
        "responsible": "Pump operator2880",
    },
    {
        "form": "add_step",
        "step": "Screed wet concrete",
        "hazard": "Wet concrete skin contact",
        "control_kind": "ppe",
        "controls": "Gloves and boots, wash station",
        "responsible": "Crew lead2880",
    },
]


class Jha2880Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2880",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def create_signed(self) -> int:
        self.post_ok("/jha", CREATE)
        jha_pk = int(self.sql("SELECT id FROM job_hazard_analyses")[0][0])
        for step in STEPS:
            self.post_ok(f"/jha/{jha_pk}", step)
        self.post_ok(
            f"/jha/{jha_pk}",
            {
                "form": "review",
                "reviewer": "Rana2880",
                "review_date": "2027-01-06",
                "review_notes": "Walked the deck with the crew",
            },
        )
        self.post_ok(
            f"/jha/{jha_pk}",
            {"form": "sign", "signer": "Omar2880", "sign_date": "2027-01-07"},
        )
        return jha_pk

    def test_week_create_review_sign_revise_export(self) -> None:
        jha_pk = self.create_signed()
        self.assertEqual(
            self.sql(
                "SELECT status, revision, reviewer, signer, review_due_date "
                "FROM job_hazard_analyses"
            ),
            [("signed", 1, "Rana2880", "Omar2880", "2027-04-10")],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(3,)])

        # Signed is read-only for steps until revised.
        _status, _h, body = self.c.post(f"/jha/{jha_pk}", STEPS[0])
        self.assertIn("signed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(3,)])

        # Revise with reason: revision 2, draft again, snapshot kept.
        self.post_ok(
            f"/jha/{jha_pk}",
            {
                "form": "revise",
                "reason": "Pump position moved",
                "revised_by": "Dina2880",
                "revised_date": "2027-01-08",
                "review_due_date": "2027-04-10",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT status, revision, reviewer, signer FROM job_hazard_analyses"
            ),
            [("draft", 2, "", "")],
        )
        history = self.sql("SELECT event, detail FROM jha_history ORDER BY id")
        revised = [d for e, d in history if e == "revised"]
        self.assertEqual(len(revised), 1)
        self.assertIn("Pump position moved", revised[0])
        self.assertIn("Omar2880", revised[0])  # revision-1 signer snapshot
        self.assertIn("Fall from edge", revised[0])

        self.post_ok(
            f"/jha/{jha_pk}",
            {
                "form": "review",
                "reviewer": "Rana2880",
                "review_date": "2027-01-09",
                "review_notes": "Re-walked after pump move",
            },
        )
        self.post_ok(
            f"/jha/{jha_pk}",
            {"form": "sign", "signer": "Omar2880", "sign_date": "2027-01-10"},
        )
        # 9 events by hand: created, 3 steps, reviewed, signed,
        # revised, reviewed, signed.
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_history"), [(9,)])
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("signed", 2)],
        )

        detail = self.get_ok(f"/jha/{jha_pk}")
        for text in (
            "Deck pour",
            "Fall from edge",
            "Rana2880",
            "Omar2880",
            "2027-04-10",
            "revision 2",
        ):
            self.assertIn(text, detail)

        export = self.get_ok(f"/jha/{jha_pk}.csv")
        rows = list(csv.DictReader(io.StringIO(export)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r["step_no"] for r in rows], ["1", "2", "3"])
        self.assertTrue(all(r["revision"] == "2" for r in rows))
        self.assertTrue(all(r["status"] == "signed" for r in rows))
        self.assertTrue(all(r["signer"] == "Omar2880" for r in rows))
        self.assertTrue(all(r["review_due_date"] == "2027-04-10" for r in rows))
        self.assertEqual(rows[2]["control_kind"], "ppe")

    def test_overdue_review_and_list_counts(self) -> None:
        self.create_signed()
        self.post_ok(
            "/jha",
            dict(
                CREATE,
                jha_id="JHA-2880B",
                task="Formwork strip",
                review_due_date="2027-01-09",
            ),
        )
        listing = self.get_ok("/jha")
        self.assertIn("signed: 1", listing)
        self.assertIn("draft: 1", listing)
        self.assertIn("overdue review: 1", listing)
        self.assertIn("JHA-2880B", listing)

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        # Empty required fields: all named at once, nothing stored.
        _status, _h, body = self.c.post("/jha", {"jha_id": "", "task": ""})
        for field in (
            "jha_id",
            "task",
            "prepared_by",
            "prepared_date",
            "review_due_date",
        ):
            self.assertIn(field, body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM job_hazard_analyses"), [(0,)])

        self.post_ok("/jha", CREATE)
        jha_pk = int(self.sql("SELECT id FROM job_hazard_analyses")[0][0])

        # Duplicate identity refused naming the ID.
        _s, _h, body = self.c.post("/jha", dict(CREATE, task="Other task"))
        self.assertIn("JHA-2880", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM job_hazard_analyses"), [(1,)])

        # Sign before review refused; review with no steps refused.
        _s, _h, body = self.c.post(
            f"/jha/{jha_pk}",
            {"form": "sign", "signer": "Omar2880", "sign_date": "2027-01-07"},
        )
        self.assertIn("review", body.lower())
        _s, _h, body = self.c.post(
            f"/jha/{jha_pk}",
            {
                "form": "review",
                "reviewer": "Rana2880",
                "review_date": "2027-01-06",
                "review_notes": "",
            },
        )
        self.assertIn("step", body.lower())
        self.assertEqual(
            self.sql("SELECT status FROM job_hazard_analyses"), [("draft",)]
        )

        # Empty hazard/control refused naming the field, no step saved.
        _s, _h, body = self.c.post(
            f"/jha/{jha_pk}",
            dict(STEPS[0], hazard="", controls=""),
        )
        self.assertIn("hazard", body)
        self.assertIn("controls", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(0,)])

        # Unknown control kind refused naming the typed value.
        _s, _h, body = self.c.post(
            f"/jha/{jha_pk}", dict(STEPS[0], control_kind="magic")
        )
        self.assertIn("magic", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(0,)])

    def test_withdraw_and_restore_keep_history(self) -> None:
        jha_pk = self.create_signed()
        self.post_ok(
            f"/jha/{jha_pk}",
            {
                "form": "withdraw",
                "reason": "Task cancelled",
                "actor": "Dina2880",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(
            self.sql("SELECT status FROM job_hazard_analyses"), [("withdrawn",)]
        )
        self.post_ok(
            f"/jha/{jha_pk}",
            {
                "form": "restore",
                "reason": "Task back on",
                "actor": "Dina2880",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql("SELECT status FROM job_hazard_analyses"), [("signed",)]
        )
        events = [r[0] for r in self.sql("SELECT event FROM jha_history ORDER BY id")]
        self.assertEqual(events[-2:], ["withdrawn", "restored"])


if __name__ == "__main__":
    unittest.main()
