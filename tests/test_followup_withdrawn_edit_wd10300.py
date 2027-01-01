"""Withdrawn incident follow-up correct/reopen refused.

Hand calculation first (today 2027-01-11): incident 2027-01-06,
FU-10300A due 2027-01-09 done 2027-01-10 by Dana10300, owner
Ownerr10300; FU-10300B due 2027-01-15 open. Live 2, open 1,
done 1, done share 50.00%. Withdraw A ("entered twice10300",
Mona10300, 2027-01-10): live 1, open 1, done 0. Correcting the
owner to Owner10300 while withdrawn must be refused naming the
withdrawal and its reason, owner and history standing;
reopening while withdrawn must be refused the same way, status
done and done-by Dana10300 standing. Restore ("sheet
confirmed10300", Omar10300): live 2, done 1, 50.00% once. Then
the same correction records once and reopen records once:
open 2, done 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupWithdrawnWd10300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Site10300",
                "street_address": "3 Ladder Way",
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
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker10300", 1, "2027-01-06", "Fell from ladder10300", "C-10300"),
        )
        conn.commit()
        conn.close()
        self.create(
            followup_id="FU-10300A",
            item="Witness statements10300",
            owner="Ownerr10300",
            due_date="2027-01-09",
            status="done",
            done_date="2027-01-10",
            done_by="Dana10300",
            evidence_note="Statements filed10300",
        )
        self.create(
            followup_id="FU-10300B",
            item="Root cause review10300",
            due_date="2027-01-15",
        )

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

    def create(self, **over: str) -> None:
        fields = {
            "followup_id": "FU-10300A",
            "incident_id": "1",
            "item": "Witness statements10300",
            "owner": "Owner10300",
            "due_date": "2027-01-09",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/incident-followups", fields)

    def act(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "item": "Witness statements10300",
            "owner": "Owner10300",
            "due_date": "2027-01-09",
            "done_by": "Dana10300",
            "reason": "owner misspelled10300",
            "actor": "Lead10300",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        _status, _h, body = self.c.post("/incident-followups/1", fields)
        return str(body)

    def row(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT owner, status, done_by, withdrawn, correction_note"
            " FROM incident_followups WHERE id=1"
        )[0]

    def test_withdrawn_correct_and_reopen_refused(self) -> None:
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 1", "done: 1", "50.00%"):
            self.assertIn(text, body)

        self.act(
            form="withdraw",
            reason="entered twice10300",
            actor="Mona10300",
            event_date="2027-01-10",
        )
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 1", "open: 1", "done: 0"):
            self.assertIn(text, body)
        owner, status, done_by, withdrawn, note = self.row()
        self.assertEqual(
            (owner, status, done_by, withdrawn), ("Ownerr10300", "done", "Dana10300", 1)
        )
        self.assertIn("entered twice10300", note)

        refusal = self.act()
        self.assertIn("withdrawn", refusal)
        self.assertIn("entered twice10300", refusal)
        self.assertEqual(self.row(), (owner, status, done_by, withdrawn, note))

        refusal = self.act(form="reopen", reason="not finished10300")
        self.assertIn("withdrawn", refusal)
        self.assertIn("entered twice10300", refusal)
        self.assertEqual(self.row(), (owner, status, done_by, withdrawn, note))

        self.act(
            form="restore",
            reason="sheet confirmed10300",
            actor="Omar10300",
        )
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 1", "done: 1", "50.00%"):
            self.assertIn(text, body)

        self.act()
        self.assertEqual(self.row()[0], "Owner10300")
        self.assertEqual(str(self.row()[4]).count("Corrected"), 1)

        self.act(form="reopen", reason="not finished10300")
        self.assertEqual(self.row()[1], "open")
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 2", "done: 0"):
            self.assertIn(text, body)


if __name__ == "__main__":
    unittest.main()
