"""Completed follow-up doer typo corrected, completion stands (wd2498).

Hand calculation first (today 2027-01-11): incident 2027-01-06,
FU-2498A due 2027-01-09 done 2027-01-10 by "Danna2498" (typo for
Dana2498) with evidence, FU-2498B due 2027-01-15 open. Live 2,
open 1, done 1, overdue 0, done 50.00%. Correcting only the doer
spelling with reason/actor/date leaves status, done date,
evidence, owner, due date and counts standing, names old -> new
and the reason on the item page, and the CSV carries Dana2498.
Blank done_by and no reason are refused by name and store
nothing; an old form without the done_by field keeps the
recorded name. Before the fix the correct form covered item,
owner and due date only and a sent done_by was silently ignored,
so a spelling error forced reopening and re-completing the item.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupDoerTypo2498Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Site2498",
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
            ("Worker2498", 1, "2027-01-06", "Fell from ladder2498", "C-2498"),
        )
        conn.commit()
        conn.close()
        self.create(
            followup_id="FU-2498A",
            item="Witness statements2498",
            due_date="2027-01-09",
            status="done",
            done_date="2027-01-10",
            done_by="Danna2498",
            evidence_note="Statements filed2498",
        )
        self.create(
            followup_id="FU-2498B",
            item="Root cause review2498",
            due_date="2027-01-15",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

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
            "followup_id": "FU-2498A",
            "incident_id": "1",
            "item": "Witness statements2498",
            "owner": "Owner2498",
            "due_date": "2027-01-09",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/incident-followups", fields)

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "item": "Witness statements2498",
            "owner": "Owner2498",
            "due_date": "2027-01-09",
            "done_by": "Dana2498",
            "reason": "name misspelled2498",
            "actor": "Lead2498",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/incident-followups/1", fields)
        return status, str(body)

    def test_doer_typo_corrected_completion_stands(self) -> None:
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 1", "done: 1", "50.00%"):
            self.assertIn(text, body)
        page = self.get_ok("/incident-followups/1")
        self.assertIn("Danna2498", page)
        self.assertIn("2027-01-10", page)

        for over, needle in (
            ({"done_by": ""}, "done_by is empty"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, refusal = self.correct(**over)
            self.assertIn(needle, refusal)
            self.assertIn("Danna2498", self.get_ok("/incident-followups.csv"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/incident-followups/1")
        self.assertIn("Done by Dana2498 on 2027-01-10", page)
        self.assertIn("status <b>done</b>", page)
        self.assertIn("Owner Owner2498", page)
        self.assertIn("due 2027-01-09", page)
        self.assertIn("Statements filed2498", page)
        self.assertIn("Danna2498", page)  # old name in correction note
        self.assertIn("name misspelled2498", page)
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 1", "done: 1", "50.00%"):
            self.assertIn(text, body)
        csv_body = self.get_ok("/incident-followups.csv")
        self.assertIn("Dana2498", csv_body)
        # wd2570: the old name stays named in the CSV
        # correction_note history column; numbers unchanged.
        self.assertIn("Danna2498 -> Dana2498", csv_body)

        # An old form without the done_by field keeps the name.
        fields = {
            "form": "correct",
            "item": "Witness statements2498",
            "owner": "Owner2498",
            "due_date": "2027-01-09",
            "reason": "checked2498",
            "actor": "Lead2498",
            "event_date": "2027-01-11",
        }
        status, _h, _b = self.c.post("/incident-followups/1", fields)
        # wd5200: every value already stands, so the identical
        # correction is refused and writes no history; the kept
        # name below is unchanged.
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already stands", _b)
        self.assertIn("Done by Dana2498", self.get_ok("/incident-followups/1"))
