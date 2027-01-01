"""Visitor induction CSV names correction history.

Hand calculation first (today 2027-01-11): VI-5700 Amal5700
induction 2027-01-05, validity 30 days entered, so valid
through 2027-02-04, acknowledged 2027-01-05 signed sheet,
live 1. Inductor recorded "Inductorr5700", host "Host5700".
Correcting inductor to "Inductor5700" and then host to
"Host Lead5700", each with a written reason, leaves valid
through and status standing, and the CSV row names both
corrections old -> new with reasons in correction_note.
Same values again and no reason are refused, nothing stored.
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


class InductionCsvHistoryWd5700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Induction Site5700",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": "VI-5700",
                "site_id": "1",
                "visitor_name": "Amal5700",
                "organisation": "Acme5700",
                "host_name": "Host5700",
                "inductor": "Inductorr5700",
                "induction_date": "2027-01-05",
                "topics": "assembly point, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-05",
                "ack_method": "signed sheet",
                "validity_days": "30",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM visitor_inductions WHERE induction_id='VI-5700'")[
                0
            ][0]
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
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "visitor_name": "Amal5700",
            "organisation": "Acme5700",
            "host_name": "Host5700",
            "inductor": "Inductorr5700",
            "induction_date": "2027-01-05",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-05",
            "ack_method": "signed sheet",
            "validity_days": "30",
            "notes": "",
            "reason": "spelling5700",
            "actor": "Lead5700",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok(f"/visitor-inductions/{self.pk}", fields)

    def test_csv_names_both_corrections(self) -> None:
        self.correct(inductor="Inductor5700", reason="inductor spelling5700")
        self.correct(
            inductor="Inductor5700",
            host_name="Host Lead5700",
            reason="host title5700",
        )
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/visitor-inductions.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["inductor"], "Inductor5700")
        self.assertEqual(row["host_name"], "Host Lead5700")
        self.assertEqual(row["valid_through"], "2027-02-04")
        self.assertIn("inductor Inductorr5700 -> Inductor5700", row["correction_note"])
        self.assertIn("inductor spelling5700", row["correction_note"])
        self.assertIn("host_name Host5700 -> Host Lead5700", row["correction_note"])
        self.assertIn("host title5700", row["correction_note"])
        # Same values and no reason refused, history stands.
        body = self.correct(inductor="Inductor5700", host_name="Host Lead5700")
        self.assertIn("already stands with these values", body)
        body = self.correct(inductor="Inductor5700", host_name="Other5700", reason="")
        self.assertIn("reason is empty", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/visitor-inductions.csv"))))
        self.assertEqual(rows[0]["host_name"], "Host Lead5700")
        self.assertEqual(rows[0]["correction_note"].count("Corrected"), 2)


if __name__ == "__main__":
    unittest.main()
