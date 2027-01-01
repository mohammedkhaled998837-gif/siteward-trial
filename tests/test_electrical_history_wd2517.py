"""Electrical correction history named in CSV export.

Hand expectation, written before running. Today 2027-01-11.
EL-2517 at "Gate cabni2517", interval 7 days entered, decided
by "Oamr2517", in service 2026-12-01, pass 2027-01-04, so
next due 2027-01-11, due today. Correcting the two spellings
with a written reason names old -> new on the page and in the
CSV correction_note column; due date and status stand. A
second correction keeps the first named. Blank location and
no reason are refused by name, nothing stored.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalHistoryWd2517Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2517",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": "EL-2517",
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Gate cabni2517",
                "interval_days": "7",
                "interval_basis": "site electrical plan2517",
                "decided_by": "Oamr2517",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )
        self.post_ok(
            "/electrical-board/1",
            {
                "form": "inspect",
                "inspection_id": "EI-2517",
                "inspected_date": "2027-01-04",
                "inspector": "Sara2517",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def correct(self, **over):
        fields = {
            "form": "correct",
            "kind": "distribution_panel",
            "location": "Gate cabin2517",
            "interval_days": "7",
            "interval_basis": "site electrical plan2517",
            "decided_by": "Omar2517",
            "in_service_date": "2026-12-01",
            "notes": "",
            "reason": "spelling2517 against the panel label",
            "actor": "Lead2517",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.c.post("/electrical-board/1", fields)

    def csv_row(self):
        status, _h, body = self.c.request("GET", "/electrical-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_correction_history_named_in_csv(self):
        status, _h, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)

        status, _h, body = self.c.request("GET", "/electrical-board/1")
        self.assertIn("Gate cabni2517", body)
        self.assertIn("Gate cabin2517", body)
        self.assertIn("Oamr2517", body)
        self.assertIn("due today", body)
        self.assertIn("2027-01-11", body)

        row = self.csv_row()
        self.assertEqual(row["location"], "Gate cabin2517")
        self.assertEqual(row["decided_by"], "Omar2517")
        self.assertEqual(row["next_due"], "2027-01-11")
        self.assertEqual(row["status"], "due today")
        self.assertIn("Gate cabni2517", row["correction_note"])
        self.assertIn("Gate cabin2517", row["correction_note"])
        self.assertIn("Oamr2517", row["correction_note"])
        self.assertIn("spelling2517", row["correction_note"])

        # Second correction keeps the first named.
        status, _h, _body = self.correct(
            notes="label photo filed2517",
            reason="notes2517 added from the label photo",
        )
        self.assertTrue(status.startswith("303"), status)
        row = self.csv_row()
        self.assertIn("Gate cabni2517", row["correction_note"])
        self.assertIn("notes2517", row["correction_note"])
        self.assertEqual(row["next_due"], "2027-01-11")

        # Blank location and no reason refused, nothing stored.
        status, _h, body = self.correct(location="")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("location", body)
        status, _h, body = self.correct(reason="")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("reason", body)
        row = self.csv_row()
        self.assertEqual(row["location"], "Gate cabin2517")


if __name__ == "__main__":
    unittest.main()
