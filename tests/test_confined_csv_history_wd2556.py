"""Confined entry correction history named in both CSV exports.

Hand calculation first (today 2027-01-11): entry CE-2556,
entrants Ann2556;Bob2556 = 2, attendant written Caraa2556
(correct Cara2556), entry supervisor written Danna2556
(correct Dana2556), in 08:00 out 10:00, closed. Correcting
both names with reasons leaves closed status, times and the
entrant count standing; the entry page names both old names,
and both CSV exports must name them too in a correction_note
column, not show the corrected names as first recorded. A
second supervisor correction keeps the first. Blank and
no-reason corrections are refused, nothing stored.
"""

import csv
import io
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ConfinedCsvHistoryWd2556Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined2556 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm2556",
                "street_address": "1 Tank Way",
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
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "Ann2556,Ann2556,Fitter,Tank Farm2556,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob2556,Bob2556,Fitter,Tank Farm2556,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster2556.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-2556",
                "type": "confined_space",
                "site": "Tank Farm2556",
                "location": "Tank 42556",
                "company_id": "OWN",
                "issued_by": "Dana2556",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann2556;Bob2556",
                "controls": "attendant Cara2556; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-2556",
                "permit_id": "CS-2556",
                "space": "Tank 42556",
                "entrants": "Ann2556;Bob2556",
                "attendant": "Caraa2556",
                "entry_supervisor": "Danna2556",
                "entered_at": "2027-01-11 08:00",
                "rescue": "Rescue team2556, radio channel 3",
                "readings": ("oxygen,20.9,at_least,19.5,%,Eve2556,2027-01-11 07:55"),
                "notes": "",
            },
        )
        self.post_ok(
            "/confined-entries/1",
            {
                "form": "exit",
                "exited_at": "2027-01-11 10:00",
                "actor": "Dana2556",
            },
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

    def csv_rows(self, path: str) -> list[dict[str, str]]:
        return list(csv.DictReader(io.StringIO(self.get_ok(path))))

    def test_correction_history_named_in_both_csvs(self) -> None:
        for fields, needle in (
            (
                {"form": "correct_attendant", "attendant": "", "reason": "x"},
                "attendant is empty",
            ),
            (
                {"form": "correct_supervisor", "entry_supervisor": "Dana2556"},
                "reason is empty",
            ),
        ):
            _status, _h, body = self.c.post("/confined-entries/1", fields)
            self.assertIn(needle, body)
        self.assertEqual(
            self.sql("SELECT attendant, entry_supervisor FROM confined_entries"),
            [("Caraa2556", "Danna2556")],
        )
        self.post_ok(
            "/confined-entries/1",
            {
                "form": "correct_attendant",
                "attendant": "Cara2556",
                "reason": "attendant name misspelled on the entry log",
            },
        )
        self.post_ok(
            "/confined-entries/1",
            {
                "form": "correct_supervisor",
                "entry_supervisor": "Dana2556",
                "reason": "supervisor name misspelled on the entry log",
            },
        )
        self.post_ok(
            "/confined-entries/1",
            {
                "form": "correct_supervisor",
                "entry_supervisor": "Dana Adel2556",
                "reason": "second name added from the permit signature",
            },
        )
        page = self.get_ok("/confined-entries/1")
        self.assertIn("attendant Cara2556", page)
        self.assertIn("entry supervisor Dana Adel2556", page)
        self.assertEqual(
            self.sql(
                "SELECT attendant, entry_supervisor, entered_at, exited_at, "
                "withdrawn FROM confined_entries"
            ),
            [
                (
                    "Cara2556",
                    "Dana Adel2556",
                    "2027-01-11 08:00",
                    "2027-01-11 10:00",
                    0,
                )
            ],
        )
        entries = self.csv_rows("/confined-entries.csv")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["status"], "closed")
        self.assertEqual(entries[0]["attendant"], "Cara2556")
        note = entries[0]["correction_note"]
        self.assertIn("Caraa2556 -> Cara2556", note)
        self.assertIn("attendant name misspelled", note)
        self.assertIn("Danna2556 -> Dana2556", note)
        self.assertIn("Dana2556 -> Dana Adel2556", note)
        board = self.csv_rows("/confined-board.csv?asof=2027-01-11")
        self.assertEqual(len(board), 1)
        self.assertEqual(board[0]["board_state"], "closed")
        self.assertEqual(board[0]["entrant_count"], "2")
        self.assertEqual(board[0]["correction_note"], note)


if __name__ == "__main__":
    unittest.main()
