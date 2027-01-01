"""Incident follow-up correction history named in CSV (wd2570).

Hand calculation first (today 2027-01-11): incident 2027-01-06,
FU-2570A due 2027-01-09 done 2027-01-10 by "Danna2570" (typo for
Dana2570), owner Owner2570; FU-2570B due 2027-01-15 open. Live 2,
open 1, done 1, done 50.00%, median completion 4 days
(2027-01-06 -> 2027-01-10). Correcting the doer spelling, then
the owner to Omar2570, each with a reason, leaves counts, status,
done date, evidence and median standing, and the CSV row names
both corrections old -> new with their reasons in a
correction_note column, median still the last column. Blank owner
and no reason are refused by name and store nothing. Before the
fix the history was on the item screen only and the CSV showed
corrected values as if first recorded.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupCsvHistory2570Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Site2570",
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
            ("Worker2570", 1, "2027-01-06", "Fell from ladder2570", "C-2570"),
        )
        conn.commit()
        conn.close()
        self.create(
            followup_id="FU-2570A",
            item="Witness statements2570",
            due_date="2027-01-09",
            status="done",
            done_date="2027-01-10",
            done_by="Danna2570",
            evidence_note="Statements filed2570",
        )
        self.create(
            followup_id="FU-2570B",
            item="Root cause review2570",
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
            "followup_id": "FU-2570A",
            "incident_id": "1",
            "item": "Witness statements2570",
            "owner": "Owner2570",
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
            "item": "Witness statements2570",
            "owner": "Owner2570",
            "due_date": "2027-01-09",
            "done_by": "Dana2570",
            "reason": "name misspelled2570",
            "actor": "Lead2570",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/incident-followups/1", fields)
        return status, str(body)

    def csv_rows(self) -> list[dict[str, str]]:
        return list(csv.DictReader(io.StringIO(self.get_ok("/incident-followups.csv"))))

    def test_correction_history_named_in_csv_counts_stand(self) -> None:
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 1", "done: 1", "50.00%"):
            self.assertIn(text, body)

        for over, needle in (
            ({"owner": ""}, "owner is empty"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, refusal = self.correct(**over)
            self.assertIn(needle, refusal)
            self.assertIn("Danna2570", self.get_ok("/incident-followups.csv"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        status, _body = self.correct(owner="Omar2570", reason="owner handed over2570")
        self.assertTrue(status.startswith("303"), status)

        page = self.get_ok("/incident-followups/1")
        self.assertIn("Done by Dana2570 on 2027-01-10", page)
        self.assertIn("status <b>done</b>", page)
        self.assertIn("Statements filed2570", page)
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 1", "done: 1", "50.00%"):
            self.assertIn(text, body)

        rows = self.csv_rows()
        self.assertEqual(list(rows[0])[-1], "median_completion_days")
        row = next(r for r in rows if r["followup_id"] == "FU-2570A")
        self.assertEqual(row["done_by"], "Dana2570")
        self.assertEqual(row["owner"], "Omar2570")
        self.assertEqual(row["status"], "done")
        self.assertEqual(row["done_date"], "2027-01-10")
        self.assertEqual(row["median_completion_days"], "4")
        note = row["correction_note"]
        self.assertIn("Danna2570 -> Dana2570", note)
        self.assertIn("name misspelled2570", note)
        self.assertIn("Owner2570 -> Omar2570", note)
        self.assertIn("owner handed over2570", note)
